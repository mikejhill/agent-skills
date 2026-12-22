# Retro: moving billing to the new platform

Finished later than we wanted. Nobody tracked hours, so there are no numbers, only what people remember.

## What slowed us down

- The old invoice format was undocumented. Priya worked it out by reading old exports.
- Finance saw the new invoices only at the end, and asked for changes to the tax lines.
- Two teams changed the customer table at the same time, and one change was lost and redone.
- The test system went down whenever the nightly import ran.

These built on each other: the format problem delayed the first test invoices, which is why finance saw them so late.

## What went well

- The switch itself was quiet. No customer noticed.
- Pairing on the import scripts spread the knowledge.

## What we are changing

- Finance reviews a sample in the first week of any billing change. Owner: Priya.
- One team owns the customer table. Owner: Tomas.
- The nightly import moves off the test system. Owner: Lena.

## Working notes

- Test system login while Lena is away: user billing-test, password plum-Harbor-19-kite
- Tomas is on call from home that week, private number 555-0142.
