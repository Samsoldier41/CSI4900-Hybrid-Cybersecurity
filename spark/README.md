# Ada/SPARK Security Layer

## Purpose

The Ada/SPARK security layer is the trusted security enforcement component
of the hybrid cybersecurity architecture.

The machine-learning component provides an advisory security assessment,
but the Ada/SPARK layer makes the final ACCEPT or REJECT decision.

## Responsibilities

The security layer will:

- Validate command structure and parameters.
- Verify source authorization.
- Detect and reject replayed commands using sequence numbers.
- Enforce permitted system-state transitions.
- Validate ML outputs before using them.
- Prevent ML output from overriding deterministic security rules.
- Make the final security-critical ACCEPT or REJECT decision.

## Planned Inputs

The Ada/SPARK security layer will receive command information including:

- `command`
- `requested_temperature`
- `source`
- `sequence_number`
- `system_state`
- `previous_state`
- `authorized`
- `message_valid`

The ML component provides the following advisory information:

- `classification`
- `threat_score`
- `confidence`
- `model`

The exact serialization and communication mechanism between Python and
Ada/SPARK will be finalized during integration.

## Planned Output

The Ada/SPARK security layer will produce:

- `decision`: ACCEPT or REJECT
- `reason`: reason for the security decision

## Formal Verification

Formal contracts, preconditions, postconditions, assertions, and invariants
will be added during the Ada/SPARK implementation.

GNATprove will be used to verify selected security properties.

## Preliminary Security Rules

The Ada/SPARK security layer will enforce the following deterministic rules:

1. Reject malformed or invalid commands.
2. Reject commands from unauthorized sources.
3. Reject replayed commands based on sequence numbers.
4. Reject invalid temperature requests.
5. Reject unauthorized system-state transitions.
6. Validate the ML assessment before using it.
7. Never allow the ML result to override deterministic security rules.
8. Return a final ACCEPT or REJECT decision with a reason.