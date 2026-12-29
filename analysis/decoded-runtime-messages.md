# Decoded Kawaii runtime diagnostics

**Source:** `classes4.dex`, Kawaii 2.1.2  
**Transform:** each encoded character is XORed with `0xB530`.  
**Evidence scope:** decoded DEX string-table entries. These are client-side diagnostic strings; this table does not assign every message to a specific callsite.

| String ID | Decoded text | Likely diagnostic category |
|---:|---|---|
| 22156 | Sign in before running scripts. | Sign-in / account state |
| 22157 | The script is empty. | Input validation |
| 22158 | The filename is too long. | Input validation |
| 22159 | The game runtime is not attached in this window. | Runtime attachment |
| 22160 | The VM bridge was not initialized after login. | Native/VM initialization |
| 22161 | Unknown runtime error. | Runtime failure |
| 22162 | You're out of free and paid time. Complete the keysystem or buy a key at lua.paramore.su to run scripts. | Access exhausted |
| 22163 | Your Kawaii access is active again. Run the script again. | Access restored |
| 22164 | Authorization expired during VM construction. Rejoin after sign-in. | Authorization expiry |
| 22165 | Execution authorization failed. | Execution authorization |
| 22166 | Farmer functionality requires the farmer build. | Build/mode mismatch |
| 22167 | Invalid script filename. | Input validation |
| 22168 | Invalid Luau filename. | Input validation |
| 22169 | Kawaii was unloaded. Restart the app to use it again. | Runtime lifecycle |
| 22170 | Kawaii authorization expired. Sign in before running scripts. | Authorization expiry |
| 22171 | Kawaii authorization is unavailable. Check your connection and try again. | Authorization/network failure |
| 22172 | Kawaii native bridge initialization failed | Native initialization |
| 22173 | Kawaii Application context is not initialized | Application lifecycle |
| 22174 | Kawaii's in-game Luau runtime is not attached. Open the patched Roblox client. | Runtime attachment |
| 22175 | Luau source must not be empty. | Input validation |

## What this establishes

The client has separate diagnostics for account sign-in, exhausted access time, authorization expiry, execution authorization failure, runtime attachment, native bridge initialization, and invalid script input. In particular, "out of free and paid time" is an explicit access-state diagnostic, while "Execution authorization failed" is a distinct runtime-stage diagnostic.

## What it does not establish

- The string table alone does not reveal the exact conditions or callsites that emit each message.
- It does not disclose the server's entitlement rules or establish which fields are required by the server.
- It does not prove that the execution endpoint runs scripts remotely.
- It does not justify removing or replacing an authorization check without an approved standalone authorization design.

The decoded messages are cross-referenced in [execution-endpoint-analysis.md](execution-endpoint-analysis.md) and evidence entry E89 in [key-flow-evidence.tsv](key-flow-evidence.tsv).
