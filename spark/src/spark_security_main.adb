with Ada.Command_Line;      use Ada.Command_Line;
with Ada.Strings.Unbounded; use Ada.Strings.Unbounded;
with Ada.Text_IO;           use Ada.Text_IO;
with Command_Codec;         use Command_Codec;
with Security;              use Security;
with Security.Controller;   use Security.Controller;

--  Reads one JSON request per line on standard input and writes one JSON
--  decision per line on standard output.
--
--    spark_security_main             stateless: each request carries its
--                                    Previous_Sequence and Current_State
--    spark_security_main --stateful  the SPARK controller keeps the last
--                                    sequence number, the system state and
--                                    the safe state between requests
procedure Spark_Security_Main is
   Stateful : Boolean := False;
   C        : Controller_State;
   Data     : Command_Data;
   Result   : Validation_Result;
   Error    : Unbounded_String;
begin
   for I in 1 .. Argument_Count loop
      if Argument (I) = "--stateful" then
         Stateful := True;
      else
         Put_Line (Standard_Error,
                   "usage: spark_security_main [--stateful]");
         Set_Exit_Status (Failure);
         return;
      end if;
   end loop;

   while not End_Of_File loop
      declare
         Line : constant String := Get_Line;
      begin
         if Line'Length > 0 then
            Decode (Line, Stateful, Data, Error);

            --  Every request, decodable or not, is decided by SPARK
            if Stateful then
               Process (C, Data, Result);
               Put_Line (Encode_Stateful (Result, Data, Error, C));
            else
               Result := Validate_Command (Data);
               Put_Line (Encode (Result, Data, Error));
            end if;

            Flush;
         end if;
      end;
   end loop;
end Spark_Security_Main;
