package body Json_Lite
  with SPARK_Mode => Off
is
   function Parse (Line : String) return Object is
      Obj : Object;
      Pos : Natural := Line'First;

      procedure Fail (Message : String) is
      begin
         raise Parse_Error with Message;
      end Fail;

      function At_End return Boolean is (Pos > Line'Last);

      procedure Skip_Spaces is
      begin
         while not At_End
           and then Line (Pos) in ' ' | ASCII.HT | ASCII.CR | ASCII.LF
         loop
            Pos := Pos + 1;
         end loop;
      end Skip_Spaces;

      procedure Expect (C : Character) is
      begin
         Skip_Spaces;
         if At_End or else Line (Pos) /= C then
            Fail ("expected '" & C & "'");
         end if;
         Pos := Pos + 1;
      end Expect;

      function Parse_String return Unbounded_String is
         Result : Unbounded_String;
      begin
         Expect ('"');
         loop
            if At_End then
               Fail ("unterminated string");
            end if;

            case Line (Pos) is
               when '"' =>
                  Pos := Pos + 1;
                  return Result;

               when '\' =>
                  if Pos = Line'Last then
                     Fail ("unterminated escape");
                  end if;
                  Pos := Pos + 1;
                  case Line (Pos) is
                     when '"' | '\' | '/' =>
                        Append (Result, Line (Pos));
                     when 'n' =>
                        Append (Result, ASCII.LF);
                     when 't' =>
                        Append (Result, ASCII.HT);
                     when others =>
                        --  Unicode and control escapes are never needed by
                        --  the protocol, so they are refused
                        Fail ("unsupported escape");
                  end case;
                  Pos := Pos + 1;

               when Character'Val (0) .. Character'Val (31) =>
                  Fail ("control character in string");

               when others =>
                  Append (Result, Line (Pos));
                  Pos := Pos + 1;
            end case;
         end loop;
      end Parse_String;

      --  Validates the JSON number grammar and returns the text unchanged
      function Parse_Number return Unbounded_String is
         Start : constant Positive := Pos;

         procedure Digits_Required is
         begin
            if At_End or else Line (Pos) not in '0' .. '9' then
               Fail ("malformed number");
            end if;
            while not At_End and then Line (Pos) in '0' .. '9' loop
               Pos := Pos + 1;
            end loop;
         end Digits_Required;
      begin
         if Line (Pos) = '-' then
            Pos := Pos + 1;
         end if;

         if not At_End and then Line (Pos) = '0' then
            Pos := Pos + 1;
         else
            Digits_Required;
         end if;

         if not At_End and then Line (Pos) = '.' then
            Pos := Pos + 1;
            Digits_Required;
         end if;

         if not At_End and then Line (Pos) in 'e' | 'E' then
            Pos := Pos + 1;
            if not At_End and then Line (Pos) in '+' | '-' then
               Pos := Pos + 1;
            end if;
            Digits_Required;
         end if;

         return To_Unbounded_String (Line (Start .. Pos - 1));
      end Parse_Number;

      procedure Parse_Literal (Word : String) is
      begin
         if Pos + Word'Length - 1 > Line'Last
           or else Line (Pos .. Pos + Word'Length - 1) /= Word
         then
            Fail ("unexpected token");
         end if;
         Pos := Pos + Word'Length;
      end Parse_Literal;

      procedure Parse_Member is
         M : Member;
      begin
         M.Key := Parse_String;

         if Find (Obj, To_String (M.Key)) /= 0 then
            Fail ("duplicate key " & To_String (M.Key));
         end if;

         Expect (':');
         Skip_Spaces;

         if At_End then
            Fail ("missing value");
         end if;

         case Line (Pos) is
            when '"' =>
               M.Kind := JSON_STRING;
               M.Text := Parse_String;
            when '-' | '0' .. '9' =>
               M.Kind := JSON_NUMBER;
               M.Text := Parse_Number;
            when 't' =>
               Parse_Literal ("true");
               M.Kind := JSON_BOOLEAN;
               M.Bool := True;
            when 'f' =>
               Parse_Literal ("false");
               M.Kind := JSON_BOOLEAN;
               M.Bool := False;
            when 'n' =>
               Parse_Literal ("null");
               M.Kind := JSON_NULL;
            when others =>
               Fail ("unsupported value for " & To_String (M.Key));
         end case;

         if Obj.Count = Max_Members then
            Fail ("too many members");
         end if;
         Obj.Count := Obj.Count + 1;
         Obj.Members (Obj.Count) := M;
      end Parse_Member;

   begin
      if Line'Length > Max_Line_Length then
         Fail ("line too long");
      end if;

      Expect ('{');
      Skip_Spaces;

      if not At_End and then Line (Pos) = '}' then
         Pos := Pos + 1;
      else
         loop
            Parse_Member;
            Skip_Spaces;
            exit when not At_End and then Line (Pos) = '}';
            Expect (',');
         end loop;
         Pos := Pos + 1;
      end if;

      Skip_Spaces;
      if not At_End then
         Fail ("trailing data");
      end if;

      return Obj;
   end Parse;

   function Find (Obj : Object; Key : String) return Natural is
   begin
      for I in 1 .. Obj.Count loop
         if To_String (Obj.Members (I).Key) = Key then
            return I;
         end if;
      end loop;
      return 0;
   end Find;

   procedure Append_Quoted (Buffer : in out Unbounded_String; S : String) is
   begin
      Append (Buffer, '"');
      for C of S loop
         case C is
            when '"' | '\' =>
               Append (Buffer, '\');
               Append (Buffer, C);
            when Character'Val (0) .. Character'Val (31) =>
               Append (Buffer, ' ');
            when others =>
               Append (Buffer, C);
         end case;
      end loop;
      Append (Buffer, '"');
   end Append_Quoted;

end Json_Lite;
