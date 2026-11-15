--  Stateful security controller. Unlike Validate_Command, which trusts the
--  caller for the previous sequence number and the current system state,
--  the controller keeps both itself and only changes them through accepted
--  commands or by entering the safe state.
package Security.Controller
  with SPARK_Mode => On
is
   --  Number of recent rejections that forces the system into the safe state
   Safe_Mode_Threshold : constant := 5;

   type Rejection_Count is range 0 .. Safe_Mode_Threshold;

   type Controller_State is record
      State             : System_State    := STOPPED;
      Last_Sequence     : Natural         := 0;
      Recent_Rejections : Rejection_Count := 0;
      Safe_Mode         : Boolean         := False;
   end record;

   --  Invariant: the safe state means the process is stopped
   function Consistent (C : Controller_State) return Boolean is
     (if C.Safe_Mode then C.State = STOPPED);

   --  State reached when Command is accepted in State
   function Next_State
     (State : System_State; Command : Command_Type) return System_State
   is
     (case Command is
         when START  => RUNNING,
         when STOP   => STOPPED,
         when others => State);

   --  The command as seen by the deterministic rules: the previous sequence
   --  number and the current state come from the controller, never from the
   --  caller
   function Effective
     (C : Controller_State; Data : Command_Data) return Command_Data
   is
     ((Data with delta
         Previous_Sequence => C.Last_Sequence,
         Current_State     => C.State));

   procedure Process
     (C      : in out Controller_State;
      Data   : Command_Data;
      Result : out Validation_Result)
   with
     Pre  => Consistent (C),
     Post =>
       Consistent (C)

       --  Every accepted command passed every rule against the controller's
       --  own state
       and then
         (if Result.Decision = ALLOW then
            Deterministic_Rules_Pass (Effective (C'Old, Data))
            and then ML_Allows (Data.ML))

       --  In the safe state only STATUS can be accepted
       and then
         (if C'Old.Safe_Mode and then Result.Decision = ALLOW then
            Data.Command = STATUS)

       --  Sequence numbers never go back; an accepted command consumes its
       --  number, so replaying it is rejected afterwards
       and then C.Last_Sequence >= C'Old.Last_Sequence
       and then
         (if Result.Decision = ALLOW then
            Data.Sequence_Number > C'Old.Last_Sequence
            and then C.Last_Sequence = Data.Sequence_Number
          else
            C.Last_Sequence = C'Old.Last_Sequence)

       --  Only permitted state transitions occur: an accepted command
       --  follows Next_State, a rejected one leaves the state unchanged
       --  unless it forces the safe (stopped) state
       and then
         (if Result.Decision = ALLOW then
            C.State = Next_State (C'Old.State, Data.Command)
          elsif C.Safe_Mode and then not C'Old.Safe_Mode then
            C.State = STOPPED
          else
            C.State = C'Old.State)

       --  The reason is consistent with the decision
       and then
         (Result.Decision = ALLOW) = (Result.Reason = VALID_COMMAND);

end Security.Controller;
