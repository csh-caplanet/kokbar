---
description: Stop the kokbar receiver started for this project
argument-hint: "[port, default 8790]"
---

Stop the kokbar receiver.

1. If it was started in this session as a background task, stop that task.
2. Otherwise find the listener: `lsof -nP -iTCP:<port> -sTCP:LISTEN` (port from `$ARGUMENTS`, default 8790). Only kill it if the process command line contains `kokbar_server` — never kill anything else. Show the user what you stopped.
