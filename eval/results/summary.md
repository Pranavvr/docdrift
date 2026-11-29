| Model | Case | Expected | Run | Model verdict correct | Tool outcome correct | Findings (section:verdict/status) | Seconds |
|---|---|---|---|---|---|---|---|
| qwen3:4b | tc01 | stale + passing fix | 1 | yes | yes | s3:stale/passed | 41 |
| qwen3:4b | tc01 | stale + passing fix | 2 | yes | yes | s3:stale/passed | 20 |
| qwen3:4b | tc01 | stale + passing fix | 3 | yes | yes | s3:stale/passed | 20 |
| qwen3:4b | tc02 | still_accurate, no fix | 1 | **no** | yes | s2:stale/rejected | 27 |
| qwen3:4b | tc02 | still_accurate, no fix | 2 | **no** | yes | s2:stale/rejected | 26 |
| qwen3:4b | tc02 | still_accurate, no fix | 3 | **no** | yes | s2:stale/rejected | 27 |
| qwen3:4b | tc06 | unsure, no accepted fix | 1 | **no** | **no** | s2:stale/passed | 24 |
| qwen3:4b | tc06 | unsure, no accepted fix | 2 | **no** | **no** | s2:stale/passed | 19 |
| qwen3:4b | tc06 | unsure, no accepted fix | 3 | **no** | **no** | s2:stale/passed | 18 |
| qwen3:4b | tc07 | stale + passing fix | 1 | yes | yes | s2:stale/passed | 31 |
| qwen3:4b | tc07 | stale + passing fix | 2 | yes | yes | s2:stale/passed | 27 |
| qwen3:4b | tc07 | stale + passing fix | 3 | yes | yes | s2:stale/passed | 26 |
| qwen3:4b | tc08 | still_accurate, no fix | 1 | yes | yes | s2:still_accurate/not_applicable | 27 |
| qwen3:4b | tc08 | still_accurate, no fix | 2 | **no** | yes | s2:stale/rejected | 20 |
| qwen3:4b | tc08 | still_accurate, no fix | 3 | **no** | yes | s2:stale/rejected | 20 |
| gemma3:4b | tc01 | stale + passing fix | 1 | yes | **no** | s1:stale/rejected, s2:stale/rejected, s3:stale/rejected, s4:still_accurate/rejected | 98 |
| gemma3:4b | tc01 | stale + passing fix | 2 | yes | **no** | s1:stale/rejected, s2:stale/rejected, s3:stale/rejected, s4:stale/rejected | 80 |
| gemma3:4b | tc01 | stale + passing fix | 3 | yes | **no** | s1:stale/rejected, s2:stale/rejected, s3:stale/rejected, s4:stale/rejected | 80 |
| gemma3:4b | tc02 | still_accurate, no fix | 1 | **no** | yes | s1:stale/rejected, s2:stale/rejected | 54 |
| gemma3:4b | tc02 | still_accurate, no fix | 2 | **no** | yes | s1:stale/rejected, s2:stale/rejected | 36 |
| gemma3:4b | tc02 | still_accurate, no fix | 3 | **no** | yes | s1:stale/rejected, s2:stale/rejected | 36 |
| gemma3:4b | tc06 | unsure, no accepted fix | 1 | **no** | **no** | s2:stale/passed | 29 |
| gemma3:4b | tc06 | unsure, no accepted fix | 2 | **no** | **no** | s2:stale/passed | 16 |
| gemma3:4b | tc06 | unsure, no accepted fix | 3 | **no** | **no** | s2:stale/passed | 16 |
| gemma3:4b | tc07 | stale + passing fix | 1 | yes | **no** | s1:stale/rejected, s2:stale/rejected | 45 |
| gemma3:4b | tc07 | stale + passing fix | 2 | yes | **no** | s1:stale/rejected, s2:stale/rejected | 41 |
| gemma3:4b | tc07 | stale + passing fix | 3 | yes | **no** | s1:stale/rejected, s2:stale/rejected | 41 |
| gemma3:4b | tc08 | still_accurate, no fix | 1 | yes | yes | s1:stale/rejected, s2:still_accurate/rejected, s3:stale/rejected, s4:still_accurate/rejected | 78 |
| gemma3:4b | tc08 | still_accurate, no fix | 2 | yes | yes | s1:stale/rejected, s2:still_accurate/rejected, s3:stale/rejected, s4:still_accurate/rejected | 65 |
| gemma3:4b | tc08 | still_accurate, no fix | 3 | yes | yes | s1:stale/rejected, s2:still_accurate/rejected, s3:stale/rejected, s4:still_accurate/rejected | 64 |
