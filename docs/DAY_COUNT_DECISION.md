# Day-Count Convention Decision

## Decision

The initial bond engine supports Actual/365 Fixed as an explicit project assumption.

## Meaning

Calculate the year fraction as the actual number of elapsed calendar days divided by 365, including periods that cross leap years.

## Scope

This is an implementation choice because the challenge statement does not specify a day-count convention. It is not being presented as the required convention for any particular bond market. Other day-count conventions are out of scope for the initial version.

## Input and validation

Inputs must explicitly identify `ACT/365F`. The engine must reject unsupported or missing day-count conventions rather than silently applying a default.

## Tests to add

- A normal date interval uses actual elapsed days divided by 365.
- A date interval crossing February 29 still uses 365 as the denominator.
- An unsupported or missing convention is rejected.