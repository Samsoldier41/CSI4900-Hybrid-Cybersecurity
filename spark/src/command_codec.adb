with Ada.Characters.Handling; use Ada.Characters.Handling;
with Ada.Exceptions;          use Ada.Exceptions;
with Ada.Strings.Maps;        use Ada.Strings.Maps;
with Ada.Strings.Fixed;       use Ada.Strings.Fixed;
with Json_Lite;               use Json_Lite;

package body Command_Codec
  with SPARK_Mode => Off
is
   Decode_Error : exception;

   procedure Fail (Message : String) is
   begin
      raise Decode_Error with Message;
   end Fail;

   function Present (Obj : Object; Key : String) return Boolean is
     (Find (Obj, Key) /= 0
      and then Obj.Members (Find (Obj, Key)).Kind /= JSON_NULL);

   function Get (Obj : Object; Key : String) return Member is
   begin
      if not Present (Obj, Key) then
         Fail ("missing " & Key);
      end if;
      return Obj.Members (Find (Obj, Key));
   end Get;

   function Get_String (Obj : Object; Key : String) return String is
      M : constant Member := Get (Obj, Key);
   begin
      if M.Kind /= JSON_STRING then
         Fail (Key & " must be a string");
      end if;
      return To_String (M.Text);
   end Get_String;

   --  JSON booleans, or the 0/1 integers used by the dataset
   function Get_Boolean (Obj : Object; Key : String) return Boolean is
      M : constant Member := Get (Obj, Key);
   begin
      if M.Kind = JSON_BOOLEAN then
         return M.Bool;
      elsif M.Kind = JSON_NUMBER and then To_String (M.Text) = "0" then
         return False;
      elsif M.Kind = JSON_NUMBER and then To_String (M.Text) = "1" then
         return True;
      end if;
      Fail (Key & " must be a boolean");
      return False;
   end Get_Boolean;

   function Get_Natural (Obj : Object; Key : String) return Natural is
      M    : constant Member := Get (Obj, Key);
      Text : constant String := To_String (M.Text);
   begin
      if M.Kind /= JSON_NUMBER
        or else Text'Length > 9
        or else (for some C of Text => C not in '0' .. '9')
      then
         Fail (Key & " must be a non-negative integer");
      end if;
      return Natural'Value (Text);
   end Get_Natural;

   --  Converts a number with at most one significant decimal into tenths
   --  of a degree, without going through floating point
   function Get_Tenths (Obj : Object; Key : String) return Integer is
      M        : constant Member := Get (Obj, Key);
      Text     : constant String := To_String (M.Text);
      Negative : constant Boolean := Text'Length > 0 and then Text (1) = '-';
      Body_Text : constant String :=
        (if Negative then Text (2 .. Text'Last) else Text);
      Dot      : constant Natural := Index (Body_Text, ".");
   begin
      if M.Kind /= JSON_NUMBER
        or else Index (Body_Text, "e") /= 0
        or else Index (Body_Text, "E") /= 0
      then
         Fail (Key & " must be a plain decimal number");
      end if;

      declare
         Whole : constant String :=
           (if Dot = 0 then Body_Text
            else Body_Text (Body_Text'First .. Dot - 1));
         Fraction : constant String :=
           (if Dot = 0 then ""
            else Trim (Body_Text (Dot + 1 .. Body_Text'Last),
                       Null_Set,
                       To_Set ("0")));
         Tenths : Integer;
      begin
         if Whole'Length > 6 or else Fraction'Length > 1 then
            Fail (Key & " must have at most one decimal");
         end if;

         Tenths := Integer'Value (Whole) * 10;
         if Fraction'Length = 1 then
            Tenths := Tenths + Integer'Value (Fraction);
         end if;

         return (if Negative then -Tenths else Tenths);
      end;
   end Get_Tenths;

   function Get_Probability (Obj : Object; Key : String) return Probability
   is
      M     : constant Member := Get (Obj, Key);
      Text  : constant String := To_String (M.Text);
      Exp   : constant Natural :=
        Index (Text, To_Set ("eE"));
      X     : Long_Float;
   begin
      if M.Kind /= JSON_NUMBER then
         Fail (Key & " must be a number");
      end if;

      --  Ada needs a decimal point before an exponent ("1e-05" -> "1.0e-05")
      if Exp /= 0 and then Index (Text, ".") = 0 then
         X := Long_Float'Value
           (Text (Text'First .. Exp - 1) & ".0" & Text (Exp .. Text'Last));
      else
         X := Long_Float'Value (Text);
      end if;

      if X < 0.0 or else X > 1.0 then
         Fail (Key & " must be between 0 and 1");
      end if;
      return Probability (X);
   end Get_Probability;

   function Decode_ML (Obj : Object) return ML_Assessment is
      ML : ML_Assessment;
   begin
      if not Present (Obj, "Classification")
        and then not Present (Obj, "Threat_Score")
        and then not Present (Obj, "Confidence")
      then
         return (Status => ML_UNAVAILABLE, others => <>);
      end if;

      begin
         declare
            Class : constant String :=
              To_Upper (Get_String (Obj, "Classification"));
         begin
            if Class = "NORMAL" then
               ML.Classification := NORMAL;
            elsif Class = "SUSPICIOUS" then
               ML.Classification := SUSPICIOUS;
            else
               Fail ("unknown classification");
            end if;
         end;
         ML.Threat_Score := Get_Probability (Obj, "Threat_Score");
         ML.Confidence := Get_Probability (Obj, "Confidence");
         ML.Status := ML_AVAILABLE;
      exception
         when Decode_Error | Constraint_Error =>
            ML := (Status => ML_MALFORMED, others => <>);
      end;

      return ML;
   end Decode_ML;

   procedure Decode
     (Line     : String;
      Stateful : Boolean;
      Data     : out Command_Data;
      Error    : out Unbounded_String)
   is
      Obj : Object;
   begin
      Data := (others => <>);
      Error := Null_Unbounded_String;

      Obj := Parse (Line);

      Data.Command := Command_Type'Value (Get_String (Obj, "Command"));
      Data.Authorized := Get_Boolean (Obj, "Authorized");
      Data.Sequence_Number := Get_Natural (Obj, "Sequence_Number");

      if not Stateful then
         Data.Previous_Sequence := Get_Natural (Obj, "Previous_Sequence");
         Data.Current_State :=
           System_State'Value (Get_String (Obj, "Current_State"));
      end if;

      if Present (Obj, "Source") then
         Data.Source :=
           (if Get_String (Obj, "Source") = "authorized_user"
            then AUTHORIZED_USER
            else UNKNOWN);
      end if;

      if Present (Obj, "Requested_Temperature") then
         Data.Has_Temperature := True;
         Data.Requested_Temperature :=
           Get_Tenths (Obj, "Requested_Temperature");
      end if;

      Data.ML := Decode_ML (Obj);

      --  Read last, so that a request that fails to decode keeps
      --  Message_Valid = False
      Data.Message_Valid := Get_Boolean (Obj, "Message_Valid");

   exception
      when E : Parse_Error | Decode_Error =>
         Data.Message_Valid := False;
         Error := To_Unbounded_String (Exception_Message (E));
      when Constraint_Error =>
         Data.Message_Valid := False;
         Error := To_Unbounded_String ("invalid field value");
   end Decode;

   procedure Append_Field
     (Buffer : in out Unbounded_String; Key : String; Value : String) is
   begin
      Append (Buffer, ",");
      Append_Quoted (Buffer, Key);
      Append (Buffer, ":");
      Append_Quoted (Buffer, Value);
   end Append_Field;

   function Encode_Fields
     (Result : Validation_Result;
      Data   : Command_Data;
      Error  : Unbounded_String) return Unbounded_String
   is
      Buffer : Unbounded_String := To_Unbounded_String ("{");
   begin
      Append_Quoted (Buffer, "decision");
      Append (Buffer, ":");
      Append_Quoted (Buffer, Decision_Type'Image (Result.Decision));
      Append_Field (Buffer, "reason", Reason_Type'Image (Result.Reason));
      Append_Field (Buffer, "ml_status", ML_Status'Image (Data.ML.Status));
      if Length (Error) > 0 then
         Append_Field (Buffer, "error", To_String (Error));
      end if;
      return Buffer;
   end Encode_Fields;

   function Encode
     (Result : Validation_Result;
      Data   : Command_Data;
      Error  : Unbounded_String) return String is
     (To_String (Encode_Fields (Result, Data, Error)) & "}");

   function Encode_Stateful
     (Result : Validation_Result;
      Data   : Command_Data;
      Error  : Unbounded_String;
      C      : Controller_State) return String
   is
      Buffer : Unbounded_String := Encode_Fields (Result, Data, Error);
   begin
      Append_Field (Buffer, "state", System_State'Image (C.State));
      Append (Buffer, ",""last_sequence"":"
              & Trim (Natural'Image (C.Last_Sequence), Ada.Strings.Left));
      Append (Buffer, ",""safe_mode"":"
              & (if C.Safe_Mode then "true" else "false"));
      Append (Buffer, ",""recent_rejections"":"
              & Trim (Rejection_Count'Image (C.Recent_Rejections),
                      Ada.Strings.Left));
      return To_String (Buffer) & "}";
   end Encode_Stateful;

end Command_Codec;
