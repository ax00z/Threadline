# Procedure: examining a chat export

**Purpose:** import a chat export, keep the original unchanged, and leave a record another person can follow.
**Applies to:** WhatsApp `.txt`, Telegram `.json` and CSV exports. It does not cover taking data from a device.

1. **Open a log.** Record the case name, your name, the date and the time zone. Log each step when you do it, not afterwards.
2. **Hash the original before opening it.** Compare the result with the hash recorded at collection. If they differ, stop and report it.
   `shasum -a 256 evidence/group_chat.txt`
3. **Work from a copy.** Make the original read-only, copy it, and check that the copy has the same hash.
4. **Import the copy.** Run from this folder, with Threadline installed:
   `mkdir -p work && cp evidence/group_chat.txt work/ && python -m threadline parse work/group_chat.txt --chain --report work/intake.json -o work/messages.jsonl --stats`
5. **Check the import before analysing.**
   - The hash shown matches step 2.
   - The date order is right. If the tool says it assumed one, confirm it another way.
   - Read every excluded item in `intake.json`.
   - Compare at least five messages with the original by eye, including the first and last.
6. **Analyse.** Cite every finding by line number. Keep what the file says separate from what you think it means.
7. **Look for the other explanation.** For each person, write down what would point away from their involvement.
8. **Report.** State findings, limits and next steps. Ask someone else to check the line references.
9. **Close.** Hash the original again and log that it has not changed. Store the report, log and hashes together.

**If something goes wrong:** do not fix it quietly. Log what happened, when, and what it affected.
