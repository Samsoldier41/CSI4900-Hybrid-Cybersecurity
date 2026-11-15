with Ada.Strings.Unbounded; use Ada.Strings.Unbounded;

--  Strict parser for the flat JSON objects exchanged with Python: one object
--  per line whose values are strings, numbers, booleans or null. Anything
--  else (nesting, duplicate keys, trailing data) raises Parse_Error.
package Json_Lite
  with SPARK_Mode => Off
is
   Parse_Error : exception;

   Max_Members     : constant := 32;
   Max_Line_Length : constant := 4096;

   type Value_Kind is (JSON_STRING, JSON_NUMBER, JSON_BOOLEAN, JSON_NULL);

   --  Text holds the decoded string, or the number exactly as written
   type Member is record
      Key  : Unbounded_String;
      Kind : Value_Kind := JSON_NULL;
      Text : Unbounded_String;
      Bool : Boolean    := False;
   end record;

   type Member_Array is array (1 .. Max_Members) of Member;

   type Object is record
      Count   : Natural := 0;
      Members : Member_Array;
   end record;

   function Parse (Line : String) return Object;

   --  Index of Key in Obj, or 0 when absent
   function Find (Obj : Object; Key : String) return Natural;

   --  Append S to Buffer as a JSON string literal
   procedure Append_Quoted (Buffer : in out Unbounded_String; S : String);

end Json_Lite;
