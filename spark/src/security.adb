package body Security
  with SPARK_Mode => On
is
   function Validate_Command
     (Data : Command_Data) return Validation_Result
   is
   begin
      --  Reject invalid messages
      if not Data.Message_Valid then
         return (REJECT, INVALID_MESSAGE);
      end if;

      --  Reject unauthorized commands
      if not Data.Authorized then
         return (REJECT, UNAUTHORIZED_SOURCE);
      end if;

      --  Prevent replay attacks
      if not Is_Fresh (Data) then
         return (REJECT, REPLAYED_COMMAND);
      end if;

      --  Validate temperature requests
      if not Valid_Temperature (Data) then
         return (REJECT, INVALID_TEMPERATURE);
      end if;

      --  Validate system-state transitions
      if not Valid_Transition (Data) then
         return (REJECT, INVALID_TRANSITION);
      end if;

      --  The ML assessment is only consulted once the deterministic rules
      --  pass; a malformed assessment is treated as untrusted (fail-safe)
      if not ML_Assessment_Valid (Data.ML) then
         return (REJECT, INVALID_ML_ASSESSMENT);
      end if;

      if Data.ML.Classification = SUSPICIOUS then
         return (REJECT, ML_THREAT_DETECTED);
      end if;

      return (ALLOW, VALID_COMMAND);
   end Validate_Command;

end Security;
