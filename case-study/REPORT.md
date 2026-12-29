# Report: parcel-fee scam chat (fictional)

**Prepared by:** Amir Ranjbar, with an AI assistant that ran the steps and drafted the report  
**Date:** 30 December 2026  
**Evidence:** `group_chat.txt`, SHA-256: `f1ff7bfc323f136add18cc33c790bd0d5822a727c8ff624a8fdf1f2430c9e705`

Numbers in brackets are line numbers in the evidence file. Quotes are translated from Arabic unless the original was in English.

## 1. Summary

The chat shows a group running a fake parcel-delivery page to collect card details and bank codes, then moving money through one account. The messages are direct about this, so confidence in what the group was doing is high. Confidence in who the people really are is low, because the file only gives display names. The bank should be told about the account first, so it can try to stop any remaining money.

## 2. What was examined

One WhatsApp group export covering 28 November to 3 December 2026. It holds 44 messages from 5 people. Threadline left out 4 system notices: the encryption notice, the group being created, M. being added and Khalid D leaving (1, 2, 26, 42).

One message is a photo that was not included in the export (45). Times are as shown in the file, which does not state a time zone.

## 3. Timeline

| Date and time | Event | Line |
|---|---|---|
| 28 Nov, 20:58 | Bu Rashid creates the group. He tells the others to stop writing in the old one | 2, 3 |
| 28 Nov, 21:07 | Samer says the page is ready and looks like the delivery company's site | 7 |
| 28 Nov, 21:08 | Bu Rashid keeps the fee at 12 dirhams because "nobody suspects 12 dirhams" | 8 |
| 28 Nov, 21:10 | Noura supplies the text message for victims | 9 to 12 |
| 29 Nov, 10:14 | Samer sends the first batch to 400 numbers | 14 |
| 29 Nov, 10:51 | 31 people have opened the page, 9 entered card details and 6 entered their code | 15, 17 |
| 29 Nov, 16:37 | Khalid D drops off an envelope | 20 |
| 30 Nov, 11:02 | A victim calls the bank and the card is stopped. The group changes its link | 23 to 25 |
| 30 Nov, 11:15 | M. joins, gives an account and sets a limit of 4,900 per transfer | 26 to 28 |
| 1 Dec, 09:30 to 18:41 | Samer reports three transfers | 31 to 33 |
| 2 Dec, 00:12 | Bu Rashid tells M. to send the money abroad. M. says he sent 14,000 | 37, 38 |
| 2 Dec, 10:20 | Khalid D asks if this is legal, then leaves the group | 39, 42 |
| 3 Dec, 14:16 | Samer reports 22 cards that day | 46 |
| 3 Dec, 14:24 | Bu Rashid pauses the work and tells everyone to delete the chat | 48 |

## 4. People and roles

| Name in chat | Apparent role | Supporting lines | What points the other way |
|---|---|---|---|
| بو راشد (Bu Rashid) | Runs the group. Sets the fee, adds M., orders the transfer abroad and the deletion | 2, 8, 24, 27, 37, 48 | Nothing in the chat. The name alone does not identify him |
| سامر (Samer) | Runs the page, sends the messages and reports the transfers | 7, 14, 15, 17, 25, 31 to 33, 46 | M. has two numbers for him, so two people could be involved (50). Bu Rashid says they are the same person (51) |
| نورة (Noura) | Writes the message and watches how the bank reacts | 9, 23, 47 | No sign that she handled cards or money |
| M., introduced as Mohammed | Provides the account, sets the limit and moves the money on | 27, 28, 34, 38 | Joined on 30 Nov, after the first batch. No message shows him being told where the money came from |
| Khalid D | Carries envelopes | 18, 20 | Says he was not told what was inside (21), asks if it is legal (39) and leaves (42). Bu Rashid says "he doesn't know, he thinks it's papers" (44) |

Khalid D should be treated as a possible witness as well as a suspect. Bu Rashid's comment was made after Khalid had left, so it was not said for his benefit.

## 5. Money

| Transfer | Amount | Line |
|---|---|---|
| First | 4,900 | 31 |
| Second | 4,850 | 32 |
| Third | 4,900 | 33 |
| **Total** | **14,650** | |

M. says he sent 14,000 abroad and kept the rest (38), which leaves 650. The currency is not stated.

- **The limit.** Keeping every transfer at or below 4,900 may be a way to stay under a reporting or review level. The chat does not confirm it. Asked why, M. only says "it's easier this way" (30).
- **A possible fourth transfer.** M. first says one more is missing (34). Samer says he sent three (35), and M. says he made a mistake (36). Bank records should settle this.
- **A gap.** The chat does not show how card details became these transfers, or what was in the envelopes.

## 6. What this file cannot prove

- **Who these people are.** A display name can be anything, and the export has no phone numbers.
- **That it is complete.** An older group existed (3), a photo is missing (45), a call took place outside the chat (40, 41) and members were told to delete messages (48).
- **That it was never edited.** The hash shows the file has not changed since it was hashed. It says nothing about changes made before that.
- **That the numbers are true.** The victim counts and transfers are the group's own claims.

## 7. Next steps

1. **Bank:** report account TEST-ACC-0071 and ask for its records from 30 November, including any fourth transfer and the payment abroad.
2. **Bank:** ask which customers used the two links, so that their cards can be stopped.
3. **Phone:** arrange a full extraction, to look for the older group, the missing photo and the phone numbers behind each name.
4. **Links:** ask the hosting company to keep its records for both pages (7, 25), then take the pages down.
5. **Khalid D:** interview him about the envelopes, the shop in Deira and who paid him.
