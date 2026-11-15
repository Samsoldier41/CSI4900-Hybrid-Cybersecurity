with Ada.Strings.Unbounded; use Ada.Strings.Unbounded;
with Security;              use Security;
with Security.Controller;   use Security.Controller;

--  Conversion between the JSON protocol used by integration/spark_adapter.py
--  and the SPARK types. This unit is outside the proof: it only builds a
--  Command_Data, and any request it cannot decode becomes a message with
--  Message_Valid = False, which the SPARK rules always reject.
package Command_Codec
  with SPARK_Mode => Off
is
   --  In stateful mode Previous_Sequence and Current_State are not read:
   --  the controller provides them
   procedure Decode
     (Line     : String;
      Stateful : Boolean;
      Data     : out Command_Data;
      Error    : out Unbounded_String);

   function Encode
     (Result : Validation_Result;
      Data   : Command_Data;
      Error  : Unbounded_String) return String;

   function Encode_Stateful
     (Result : Validation_Result;
      Data   : Command_Data;
      Error  : Unbounded_String;
      C      : Controller_State) return String;

end Command_Codec;
