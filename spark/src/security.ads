package Security
  with SPARK_Mode => On
is
   --  Permitted range for SET_TEMPERATURE requests
   Min_Temperature : constant := 16;
   Max_Temperature : constant := 30;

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
      ML_THREAT_DETECTED);

   --  Reasons produced by the deterministic rules alone
   subtype Deterministic_Reason is Reason_Type
     range INVALID_MESSAGE .. INVALID_TRANSITION;

   --  Commands supported by the system
   type Command_Type is
     (STATUS, SET_TEMPERATURE, START, STOP);

   --  System operating states
   type System_State is
     (STOPPED, RUNNING);

   --  Advisory assessment produced by the ML detector
   type Classification_Type is (NORMAL, SUSPICIOUS);

   type Probability is delta 0.0001 range 0.0 .. 1.0;

   type ML_Assessment is record
      Classification : Classification_Type;
      Threat_Score   : Probability;
      Confidence     : Probability;
   end record;

   --  Information required to validate a command
   type Command_Data is record
      Command               : Command_Type;
      Authorized            : Boolean;
      Message_Valid         : Boolean;
      Sequence_Number       : Natural;
      Previous_Sequence     : Natural;
      Requested_Temperature : Integer;
      Current_State         : System_State;
      ML                    : ML_Assessment;
   end record;

   --  Final decision with its reason
   type Validation_Result is record
      Decision : Decision_Type;
      Reason   : Reason_Type;
   end record;

   --  Rule 3: sequence numbers must strictly increase
   function Is_Fresh (Data : Command_Data) return Boolean is
     (Data.Sequence_Number > Data.Previous_Sequence);

   --  Rule 4: temperature requests must stay within the permitted range
   function Valid_Temperature (Data : Command_Data) return Boolean is
     (Data.Command /= SET_TEMPERATURE
      or else Data.Requested_Temperature
                in Min_Temperature .. Max_Temperature);

   --  Rule 5: START only when stopped, STOP only when running
   function Valid_Transition (Data : Command_Data) return Boolean is
     (case Data.Command is
         when START  => Data.Current_State = STOPPED,
         when STOP   => Data.Current_State = RUNNING,
         when others => True);

   --  Rules 1 to 5 combined
   function Deterministic_Rules_Pass (Data : Command_Data) return Boolean is
     (Data.Message_Valid
      and then Data.Authorized
      and then Is_Fresh (Data)
      and then Valid_Temperature (Data)
      and then Valid_Transition (Data));

   --  Rule 6: the classification must agree with the threat score, and the
   --  confidence is the probability of the predicted class (so >= 0.5)
   function ML_Assessment_Valid (ML : ML_Assessment) return Boolean is
     (ML.Confidence >= 0.5
      and then
        (case ML.Classification is
            when SUSPICIOUS => ML.Threat_Score >= 0.5,
            when NORMAL     => ML.Threat_Score <= 0.5));

   --  Check whether a command is authorized and valid
   function Validate_Command
     (Data : Command_Data) return Validation_Result
   with
     Post =>
       --  Rule 7: the ML result can never override a deterministic rejection
       (if not Deterministic_Rules_Pass (Data) then
          Validate_Command'Result.Decision = REJECT
          and then Validate_Command'Result.Reason in Deterministic_Reason)

       --  A command is allowed exactly when every rule passes
       and then
         (Validate_Command'Result.Decision = ALLOW) =
           (Deterministic_Rules_Pass (Data)
            and then ML_Assessment_Valid (Data.ML)
            and then Data.ML.Classification = NORMAL)

       --  Rule 8: the reason is consistent with the decision
       and then
         (Validate_Command'Result.Decision = ALLOW) =
           (Validate_Command'Result.Reason = VALID_COMMAND);

end Security;
