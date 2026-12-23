# Settings

| Setting | Meaning |
| --- | --- |
| `http.listen` | address and port of the web application |
| `http.public_url` | address that is written into the mails |
| `database.url` | address of the database, without a password |
| `database.password_file` | file with the password for the database |
| `relay.endpoint` | address of the mail relay |
| `relay.key_file` | file with the key for the mail relay |
| `bounces.user` | user name with which the relay calls the bounce webhook |
| `bounces.password_file` | file with the password for that user |

The deployment puts the files with passwords and keys into `/run/secrets` on the
host. `database.password`, `relay.key` and `bounces.password` also exist, for a
quick try on a laptop; if they are set, the files are not read.

`GET /health` of the web application answers 200 as soon as the database can be
reached and its tables are up to date.
