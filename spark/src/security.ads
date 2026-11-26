package Security
  with SPARK_Mode => On
is
   --  Permitted range for SET_TEMPERATURE requests, in tenths of a degree
   --  Celsius (16.0 .. 30.0 degrees)
   Min_Temperature : constant := 160;
   Max_Temperature : constant := 300;

   --  Final security decision ("accept" is an Ada reserved word, hence ALLOW)
   type Decision_Type is (ALLOW, REJECT);

   --  Reason attached to every decision
   type Reason_Type is
     (VALID_COMMAND,
      INVALID_MESSAGE,
      UNAUTHORIZED_SOURCE,
      REPLAYED_COMMAND,
      INVALID_TEMPERATURE,
      INVALID_TRANSITION,
      INVALID_ML_ASSESSMENT,
      ML_THREAT_DETECTED,
      SAFE_MODE_ACTIVE);

   --  Reasons produced by the deterministic rules alone
   subtype Deterministic_Reason is Reason_Type
     range INVALID_MESSAGE .. INVALID_TRANSITION;

   --  Commands supported by the system
   type Command_Type is
     (STATUS, SET_TEMPERATURE, START, STOP);

   --  System operating states
   type System_State is
     (STOPPED, RUNNING);

   --  Origin of the command. UNSPECIFIED means the caller did not send a
   --  source, UNKNOWN means it sent one that is not on the allowlist.
   type Source_Type is (AUTHORIZED_USER, UNSPECIFIED, UNKNOWN);

   --  Advisory assessment produced by the ML detector
   type Classification_Type is (NORMAL, SUSPICIOUS);

   type Probability is delta 0.0001 range 0.0 .. 1.0;

   --  ML_UNAVAILABLE: no assessment was sent (SPARK-only configuration or
   --  ML failure). ML_MALFORMED: an assessment was sent but could not be
   --  decoded (missing field, unknown class, score outside [0, 1]).
   type ML_Status is (ML_AVAILABLE, ML_UNAVAILABLE, ML_MALFORMED);

   type ML_Assessment is record
      Status         : ML_Status           := ML_UNAVAILABLE;
      Classification : Classification_Type := NORMAL;
      Threat_Score   : Probability         := 0.0;
      Confidence     : Probability         := 0.0;
   end record;

   --  Information required to validate a command
   type Command_Data is record
      Command               : Command_Type := STATUS;
      Source                : Source_Type  := UNSPECIFIED;
      Authorized            : Boolean      := False;
      Message_Valid         : Boolean      := False;
      Sequence_Number       : Natural      := 0;
      Previous_Sequence     : Natural      := 0;
      Has_Temperature       : Boolean      := False;
      Requested_Temperature : Integer      := 0;
      Current_State         : System_State := STOPPED;
      ML                    : ML_Assessment;
   end record;

   --  Final decision with its reason
   type Validation_Result is record
      Decision : Decision_Type := REJECT;
      Reason   : Reason_Type   := INVALID_MESSAGE;
   end record;

   --  Rule 2: the caller must have authorized the source, and a source
   --  that is named must be on the allowlist
   function Is_Authorized (Data : Command_Data) return Boolean is
     (Data.Authorized and then Data.Source /= UNKNOWN);

   --  Rule 3: sequence numbers must strictly increase
   function Is_Fresh (Data : Command_Data) return Boolean is
     (Data.Sequence_Number > Data.Previous_Sequence);

   --  Rule 4: temperature requests must carry a value within the permitted
   --  range
   function Valid_Temperature (Data : Command_Data) return Boolean is
     (Data.Command /= SET_TEMPERATURE
      or else (Data.Has_Temperature
               and then Data.Requested_Temperature
                          in Min_Temperature .. Max_Temperature));

   --  Rule 5: START only when stopped, STOP only when running
   function Valid_Transition (Data : Command_Data) return Boolean is
     (case Data.Command is
         when START  => Data.Current_State = STOPPED,
         when STOP   => Data.Current_State = RUNNING,
         when others => True);

   --  Rules 1 to 5 combined
   function Deterministic_Rules_Pass (Data : Command_Data) return Boolean is
     (Data.Message_Valid
      and then Is_Authorized (Data)
      and then Is_Fresh (Data)
      and then Valid_Temperature (Data)
      and then Valid_Transition (Data));

   --  Rule 6: the classification must agree with the threat score, and the
   --  confidence is the probability of the predicted class (so >= 0.5)
   function ML_Assessment_Valid (ML : ML_Assessment) return Boolean is
     (ML.Status = ML_AVAILABLE
      and then ML.Confidence >= 0.5
      and then
        (case ML.Classification is
            when SUSPICIOUS => ML.Threat_Score >= 0.5,
            when NORMAL     => ML.Threat_Score <= 0.5));

   --  Rule 7: the ML layer can only add rejections. An unavailable ML
   --  leaves the decision to the deterministic rules; a malformed or
   --  inconsistent assessment is treated as tampering and rejected.
   function ML_Allows (ML : ML_Assessment) return Boolean is
     (ML.Status = ML_UNAVAILABLE
      or else (ML_Assessment_Valid (ML)
               and then ML.Classification = NORMAL));

   --  Check whether a command is authorized and valid
   function Validate_Command
     (Data : Command_Data) return Validation_Result
   with
     Post =>
       --  The ML result can never override a deterministic rejection
       (if not Deterministic_Rules_Pass (Data) then
          Validate_Command'Result.Decision = REJECT
          and then Validate_Command'Result.Reason in Deterministic_Reason)

       --  A command is allowed exactly when every rule passes
       and then
         (Validate_Command'Result.Decision = ALLOW) =
           (Deterministic_Rules_Pass (Data) and then ML_Allows (Data.ML))

       --  The reason is consistent with the decision
       and then
         (Validate_Command'Result.Decision = ALLOW) =
           (Validate_Command'Result.Reason = VALID_COMMAND)

       --  Validate_Command never reports safe mode; only the controller does
       and then Validate_Command'Result.Reason /= SAFE_MODE_ACTIVE

       --  Plan requirement 1, restated with literal bounds so that a wrong
       --  Min/Max_Temperature constant cannot weaken it: no temperature
       --  outside 16.0 .. 30.0 degrees is ever accepted
       and then
         (if Validate_Command'Result.Decision = ALLOW
             and then Data.Command = SET_TEMPERATURE
          then Data.Requested_Temperature in 160 .. 300);

end Security;
