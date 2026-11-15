package body Security.Controller
  with SPARK_Mode => On
is
   procedure Process
     (C      : in out Controller_State;
      Data   : Command_Data;
      Result : out Validation_Result)
   is
   begin
      if C.Safe_Mode and then Data.Command /= STATUS then
         Result := (REJECT, SAFE_MODE_ACTIVE);
      else
         Result := Validate_Command (Effective (C, Data));
      end if;

      if Result.Decision = ALLOW then
         C.Last_Sequence := Data.Sequence_Number;
         C.State := Next_State (C.State, Data.Command);

         --  Each accepted command clears one recent rejection; the safe
         --  state is left once none remain
         if C.Recent_Rejections > 0 then
            C.Recent_Rejections := C.Recent_Rejections - 1;
         end if;

         if C.Recent_Rejections = 0 then
            C.Safe_Mode := False;
         end if;

      else
         if C.Recent_Rejections < Safe_Mode_Threshold then
            C.Recent_Rejections := C.Recent_Rejections + 1;
         end if;

         if C.Recent_Rejections = Safe_Mode_Threshold then
            C.Safe_Mode := True;
            C.State := STOPPED;
         end if;
      end if;
   end Process;

end Security.Controller;
