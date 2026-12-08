# kokjip delivery simulation

- when: 2026-11-11 11:10:21 · seed 20261111 · 100 runs · 78.8s
- result: **100/100 passed**
- reports accepted: 465 · deliveries checked (exactly once): 1579 · send attempts: 1937
- by fault: none 16/16 · 5xx 13/13 · timeout 18/18 · slow 16/16 · restart 17/17 · mixed 20/20
- ports: kokjip 8798, fakes (Slack · GitHub · webhook · kokbar · SMTP) 8799. Nothing left this machine.

| # | result | fault | destinations | pics | msg | pins | at once | bad input → code | accepted | deliveries | attempts | s | why |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | PASS | none | atelier,email,file,github,kokbar,slack,webhook | 1 | 1 | 3 | 8 | origin:403 flood:5×200 3×429 | 8 | 56 | 56 | 0.63 |  |
| 2 | PASS | 5xx | email | 6 | 4900 | 1 | 5 | origin:403 flood:5×200 3×429 | 5 | 5 | 6 | 0.84 |  |
| 3 | PASS | timeout | atelier,email | 7 | 300 | 1 | 2 | large:413 origin:403 | 2 | 4 | 5 | 1.63 |  |
| 4 | PASS | slow | file,slack,webhook | 5 | 300 | 3 | 5 | large:413 | 5 | 15 | 15 | 1.02 |  |
| 5 | PASS | restart | kokbar,webhook | 2 | 4900 | 4 | 5 | - | 5 | 10 | 20 | 0.31 |  |
| 6 | PASS | mixed | email | 10 | 4900 | 0 | 2 | large:413 flood:5×200 3×429 | 2 | 2 | 3 | 0.83 |  |
| 7 | PASS | none | atelier,email,file,github,kokbar,slack | 8 | 4900 | 1 | 4 | large:413 origin:403 | 4 | 24 | 24 | 0.43 |  |
| 8 | PASS | 5xx | (inbox only) | 4 | 1 | 4 | 8 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 8 | 0 | 0 | 0.12 |  |
| 9 | PASS | timeout | atelier,email,file,slack,webhook | 0 | 300 | 2 | 8 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 8 | 40 | 43 | 1.64 |  |
| 10 | PASS | slow | email,github | 7 | 1 | 1 | 4 | large:413 origin:403 flood:5×200 3×429 | 4 | 8 | 8 | 1.23 |  |
| 11 | PASS | restart | email,file,kokbar | 3 | 4900 | 4 | 7 | - | 7 | 21 | 32 | 0.99 |  |
| 12 | PASS | mixed | atelier,email,file,slack,webhook | 10 | 1 | 1 | 3 | origin:403 honeypot:200 flood:5×200 3×429 | 3 | 15 | 17 | 1.64 |  |
| 13 | PASS | none | atelier,email,file,github,kokbar,slack,webhook | 9 | 4900 | 2 | 7 | honeypot:200 flood:5×200 3×429 | 7 | 49 | 49 | 0.65 |  |
| 14 | PASS | 5xx | atelier,file,github,kokbar,webhook | 7 | 300 | 1 | 8 | origin:403 flood:5×200 3×429 | 8 | 40 | 49 | 0.44 |  |
| 15 | PASS | timeout | (inbox only) | 0 | 1 | 5 | 3 | origin:403 flood:5×200 3×429 | 3 | 0 | 0 | 0.11 |  |
| 16 | PASS | slow | atelier,file,github,kokbar,slack,webhook | 1 | 300 | 5 | 6 | origin:403 | 6 | 36 | 36 | 1.82 |  |
| 17 | PASS | restart | slack | 6 | 1 | 0 | 5 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 5 | 5 | 10 | 0.33 |  |
| 18 | PASS | mixed | file,kokbar,webhook | 6 | 1 | 0 | 2 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 2 | 6 | 8 | 0.54 |  |
| 19 | PASS | none | file,github,slack | 7 | 1 | 3 | 5 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 5 | 15 | 15 | 0.14 |  |
| 20 | PASS | 5xx | file,github,webhook | 2 | 4900 | 5 | 2 | origin:403 | 2 | 6 | 10 | 0.41 |  |
| 21 | PASS | timeout | file,github | 5 | 4900 | 5 | 2 | - | 2 | 4 | 5 | 1.31 |  |
| 22 | PASS | slow | file,webhook | 6 | 300 | 2 | 5 | large:413 honeypot:200 flood:5×200 3×429 | 5 | 10 | 10 | 0.53 |  |
| 23 | PASS | restart | email,file,github,kokbar,slack,webhook | 3 | 300 | 4 | 5 | - | 5 | 30 | 55 | 0.69 |  |
| 24 | PASS | mixed | slack | 1 | 4900 | 4 | 7 | origin:403 | 7 | 7 | 9 | 1.32 |  |
| 25 | PASS | none | (inbox only) | 0 | 300 | 1 | 7 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 7 | 0 | 0 | 0.12 |  |
| 26 | PASS | 5xx | (inbox only) | 5 | 300 | 3 | 1 | large:413 | 1 | 0 | 0 | 0.11 |  |
| 27 | PASS | timeout | atelier,file,github,kokbar,slack,webhook | 5 | 300 | 2 | 5 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 5 | 30 | 34 | 1.34 |  |
| 28 | PASS | slow | email,file,github | 1 | 1 | 1 | 2 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 2 | 6 | 6 | 0.83 |  |
| 29 | PASS | restart | atelier,email,file,slack,webhook | 2 | 1 | 2 | 6 | large:413 | 6 | 30 | 47 | 0.69 |  |
| 30 | PASS | mixed | (inbox only) | 10 | 1 | 1 | 5 | flood:5×200 3×429 | 5 | 0 | 0 | 0.13 |  |
| 31 | PASS | none | atelier,email,file,kokbar,webhook | 8 | 4900 | 1 | 5 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 5 | 25 | 25 | 0.45 |  |
| 32 | PASS | 5xx | (inbox only) | 7 | 4900 | 1 | 1 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 1 | 0 | 0 | 0.11 |  |
| 33 | PASS | timeout | atelier,email,github,kokbar,webhook | 0 | 4900 | 1 | 8 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 8 | 40 | 44 | 1.44 |  |
| 34 | PASS | slow | github,webhook | 7 | 300 | 5 | 2 | large:413 flood:5×200 3×429 | 2 | 4 | 4 | 0.52 |  |
| 35 | PASS | restart | atelier,slack | 10 | 1 | 0 | 3 | - | 3 | 6 | 9 | 0.31 |  |
| 36 | PASS | mixed | webhook | 3 | 300 | 5 | 2 | - | 2 | 2 | 3 | 0.31 |  |
| 37 | PASS | none | atelier,github,kokbar,slack,webhook | 0 | 4900 | 4 | 6 | large:413 origin:403 flood:5×200 3×429 | 6 | 30 | 30 | 0.13 |  |
| 38 | PASS | 5xx | atelier,email,file,webhook | 6 | 300 | 5 | 6 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 6 | 24 | 29 | 0.84 |  |
| 39 | PASS | timeout | atelier,email,file,github,kokbar,webhook | 3 | 300 | 3 | 4 | origin:403 | 4 | 24 | 28 | 1.63 |  |
| 40 | PASS | slow | kokbar,slack,webhook | 4 | 1 | 2 | 4 | - | 4 | 12 | 12 | 1.01 |  |
| 41 | PASS | restart | atelier,file | 1 | 4900 | 1 | 5 | large:413 honeypot:200 | 5 | 10 | 10 | 0.22 |  |
| 42 | PASS | mixed | (inbox only) | 1 | 4900 | 4 | 6 | - | 6 | 0 | 0 | 0.11 |  |
| 43 | PASS | none | (inbox only) | 3 | 300 | 2 | 1 | large:413 honeypot:200 | 1 | 0 | 0 | 0.11 |  |
| 44 | PASS | 5xx | atelier,email,slack,webhook | 3 | 300 | 0 | 7 | origin:403 honeypot:200 | 7 | 28 | 35 | 0.92 |  |
| 45 | PASS | timeout | github | 1 | 300 | 3 | 4 | large:413 origin:403 | 4 | 4 | 5 | 1.32 |  |
| 46 | PASS | slow | atelier | 10 | 4900 | 0 | 6 | large:413 origin:403 | 6 | 6 | 6 | 0.23 |  |
| 47 | PASS | restart | slack | 4 | 4900 | 0 | 5 | large:413 origin:403 flood:5×200 3×429 | 5 | 5 | 10 | 0.33 |  |
| 48 | PASS | mixed | email,file | 5 | 4900 | 4 | 4 | large:413 | 4 | 8 | 8 | 0.82 |  |
| 49 | PASS | none | atelier,email,file,github,kokbar,webhook | 0 | 4900 | 5 | 7 | flood:5×200 3×429 | 7 | 42 | 42 | 0.63 |  |
| 50 | PASS | 5xx | atelier,email,file,github,kokbar,slack,webhook | 7 | 1 | 1 | 6 | - | 6 | 42 | 54 | 0.92 |  |
| 51 | PASS | timeout | (inbox only) | 0 | 4900 | 4 | 8 | large:413 origin:403 honeypot:200 | 8 | 0 | 0 | 0.12 |  |
| 52 | PASS | slow | webhook | 0 | 4900 | 1 | 7 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 7 | 7 | 7 | 0.93 |  |
| 53 | PASS | restart | atelier,email,file,github,kokbar,slack | 7 | 4900 | 3 | 6 | origin:403 flood:5×200 3×429 | 6 | 36 | 60 | 0.74 |  |
| 54 | PASS | mixed | file,github,kokbar | 3 | 4900 | 1 | 3 | - | 3 | 9 | 11 | 0.51 |  |
| 55 | PASS | none | atelier | 4 | 1 | 5 | 3 | honeypot:200 | 3 | 3 | 3 | 0.21 |  |
| 56 | PASS | 5xx | kokbar,slack | 3 | 4900 | 1 | 7 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 7 | 14 | 20 | 0.33 |  |
| 57 | PASS | timeout | file,slack | 7 | 300 | 3 | 6 | large:413 origin:403 flood:5×200 3×429 | 6 | 12 | 13 | 1.34 |  |
| 58 | PASS | slow | atelier,email,file,github,webhook | 3 | 4900 | 3 | 3 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 3 | 15 | 15 | 1.25 |  |
| 59 | PASS | restart | file,github,kokbar,slack,webhook | 7 | 1 | 2 | 5 | honeypot:200 | 5 | 25 | 45 | 0.32 |  |
| 60 | PASS | mixed | atelier,file,github,kokbar,slack,webhook | 5 | 1 | 0 | 6 | - | 6 | 36 | 41 | 1.32 |  |
| 61 | PASS | 5xx | email,file,github,slack | 1 | 4900 | 4 | 7 | large:413 origin:403 honeypot:200 | 7 | 28 | 34 | 0.94 |  |
| 62 | PASS | none | atelier,email,file,github,kokbar,slack,webhook | 5 | 1 | 1 | 1 | flood:5×200 3×429 | 1 | 7 | 7 | 0.43 |  |
| 63 | PASS | slow | email,github | 3 | 1 | 5 | 2 | large:413 | 2 | 4 | 4 | 0.82 |  |
| 64 | PASS | none | webhook | 5 | 4900 | 5 | 8 | large:413 honeypot:200 | 8 | 8 | 8 | 0.13 |  |
| 65 | PASS | mixed | atelier,email,file,github,kokbar,slack,webhook | 3 | 4900 | 1 | 4 | large:413 | 4 | 28 | 36 | 1.32 |  |
| 66 | PASS | restart | (inbox only) | 6 | 1 | 0 | 2 | - | 2 | 0 | 0 | 0.21 |  |
| 67 | PASS | restart | email,file,kokbar,slack,webhook | 10 | 300 | 5 | 7 | origin:403 flood:5×200 3×429 | 7 | 35 | 57 | 0.93 |  |
| 68 | PASS | none | atelier | 8 | 300 | 0 | 2 | large:413 honeypot:200 flood:5×200 3×429 | 2 | 2 | 2 | 0.12 |  |
| 69 | PASS | none | email,kokbar,webhook | 5 | 4900 | 2 | 6 | - | 6 | 18 | 18 | 0.41 |  |
| 70 | PASS | mixed | (inbox only) | 2 | 1 | 2 | 6 | large:413 honeypot:200 | 6 | 0 | 0 | 0.11 |  |
| 71 | PASS | timeout | atelier,file,kokbar,webhook | 8 | 4900 | 4 | 6 | large:413 honeypot:200 | 6 | 24 | 26 | 1.34 |  |
| 72 | PASS | timeout | atelier,email,file,github,kokbar,slack | 5 | 4900 | 5 | 3 | large:413 honeypot:200 flood:5×200 3×429 | 3 | 18 | 22 | 1.63 |  |
| 73 | PASS | mixed | atelier,kokbar,slack | 9 | 1 | 4 | 5 | large:413 honeypot:200 | 5 | 15 | 17 | 0.33 |  |
| 74 | PASS | slow | atelier | 2 | 1 | 2 | 1 | large:413 honeypot:200 flood:5×200 3×429 | 1 | 1 | 1 | 0.11 |  |
| 75 | PASS | none | (inbox only) | 8 | 1 | 3 | 6 | honeypot:200 flood:5×200 3×429 | 6 | 0 | 0 | 0.12 |  |
| 76 | PASS | timeout | file,slack | 2 | 300 | 0 | 4 | origin:403 | 4 | 8 | 9 | 1.32 |  |
| 77 | PASS | mixed | email,file,github,kokbar,slack | 6 | 4900 | 1 | 4 | large:413 honeypot:200 | 4 | 20 | 23 | 1.33 |  |
| 78 | PASS | mixed | email,file,kokbar,slack | 1 | 1 | 0 | 3 | origin:403 honeypot:200 | 3 | 12 | 17 | 1.63 |  |
| 79 | PASS | restart | atelier,file,kokbar | 1 | 300 | 2 | 4 | honeypot:200 flood:5×200 3×429 | 4 | 12 | 16 | 0.33 |  |
| 80 | PASS | slow | atelier,email,github,slack,webhook | 10 | 300 | 1 | 2 | origin:403 honeypot:200 flood:5×200 3×429 | 2 | 10 | 10 | 1.23 |  |
| 81 | PASS | mixed | atelier,email,file,github,kokbar,slack,webhook | 1 | 4900 | 2 | 4 | large:413 | 4 | 28 | 33 | 0.82 |  |
| 82 | PASS | timeout | github,kokbar,slack,webhook | 0 | 4900 | 4 | 8 | large:413 honeypot:200 | 8 | 32 | 36 | 1.33 |  |
| 83 | PASS | restart | atelier,email,file,github,kokbar,slack,webhook | 5 | 4900 | 3 | 6 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 6 | 42 | 71 | 0.72 |  |
| 84 | PASS | restart | atelier,email,file,github,kokbar,slack,webhook | 6 | 4900 | 2 | 1 | origin:403 | 1 | 7 | 12 | 0.69 |  |
| 85 | PASS | timeout | atelier,email,github,kokbar | 6 | 1 | 1 | 3 | honeypot:200 | 3 | 12 | 15 | 1.63 |  |
| 86 | PASS | slow | atelier,file,kokbar | 2 | 300 | 1 | 8 | honeypot:200 flood:5×200 3×429 | 8 | 24 | 24 | 0.93 |  |
| 87 | PASS | 5xx | atelier,email,file,github,slack,webhook | 10 | 4900 | 5 | 7 | large:413 | 7 | 42 | 48 | 0.94 |  |
| 88 | PASS | slow | atelier,file,github,kokbar,slack,webhook | 0 | 300 | 0 | 2 | origin:403 | 2 | 12 | 12 | 0.92 |  |
| 89 | PASS | timeout | atelier,email,file,github,kokbar,slack,webhook | 6 | 300 | 4 | 2 | - | 2 | 14 | 19 | 1.62 |  |
| 90 | PASS | mixed | github,kokbar,webhook | 5 | 1 | 1 | 6 | large:413 origin:403 honeypot:200 | 6 | 18 | 21 | 1.44 |  |
| 91 | PASS | 5xx | (inbox only) | 1 | 1 | 5 | 2 | - | 2 | 0 | 0 | 0.11 |  |
| 92 | PASS | restart | atelier,email,github,kokbar,slack | 4 | 1 | 5 | 8 | - | 8 | 40 | 62 | 1.02 |  |
| 93 | PASS | restart | file,webhook | 5 | 4900 | 1 | 2 | - | 2 | 4 | 6 | 0.31 |  |
| 94 | PASS | mixed | email,kokbar | 9 | 300 | 4 | 3 | large:413 honeypot:200 flood:5×200 3×429 | 3 | 6 | 7 | 1.66 |  |
| 95 | PASS | timeout | email,github,kokbar,slack,webhook | 8 | 4900 | 0 | 5 | honeypot:200 flood:5×200 3×429 | 5 | 25 | 30 | 1.44 |  |
| 96 | PASS | mixed | atelier,email,file,github | 10 | 1 | 1 | 7 | large:413 honeypot:200 flood:5×200 3×429 | 7 | 28 | 30 | 0.85 |  |
| 97 | PASS | none | email,file | 7 | 1 | 2 | 1 | flood:5×200 3×429 | 1 | 2 | 2 | 0.42 |  |
| 98 | PASS | mixed | email,file,github,kokbar,slack,webhook | 1 | 300 | 0 | 4 | honeypot:200 | 4 | 24 | 33 | 1.32 |  |
| 99 | PASS | slow | email,slack | 5 | 300 | 5 | 8 | large:413 origin:403 honeypot:200 flood:5×200 3×429 | 8 | 16 | 16 | 1.94 |  |
| 100 | PASS | timeout | email,webhook | 5 | 300 | 0 | 5 | origin:403 flood:5×200 3×429 | 5 | 10 | 12 | 1.64 |  |
