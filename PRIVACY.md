# Newton privacy notice (version 0.1.0)

This notice was checked against the code. **No lawyer has reviewed it.**
You are using an AI system, not a person. It can be wrong.

## Kept on this computer
- **Database** (`~/.local/share/newton`): chats and answers, error messages from providers, research,
  notes, tasks, calendar, study and focus records, token counts, provider names, addresses and models,
  settings (your name, exam, weather city, "18 or over" answer) and the names and locations of PDFs
  you opened in the reader.
- **Attachments** (same folder): screenshots, images and PDFs, saved when attached, even if not sent.
- **Automatic backups** (`backups-auto/` there): daily zips of database and attachments, newest 7 kept.
  You can switch them off. Deleted items stay in older backups until those are replaced.
- **Other:** an error log (`~/.local/state/newton`), lock and temporary files (`~/.cache/newton`,
  `$XDG_RUNTIME_DIR/newton`), menu and autostart entries, and files you export or back up.

Nothing is encrypted by Newton. Your desktop or browser may keep its own clipboard, notification,
recent-file and browsing history.

**API keys** go to the desktop keyring (such as KWallet), or stay in memory until you quit. Newton can
also use `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `OPENROUTER_API_KEY` from your
environment. Keys are left out of the database and backups, unless you type one anywhere else (a chat,
a note, an endpoint address) or a provider's error message quotes it.

## Sent off this computer
Each service also sees your internet address.
- **AI questions,** to your chosen provider, under your account and its terms: your text, attachments,
  earlier messages and attachments in that chat, PDF file names (not to Gemini), today's date,
  "Class 12", your target exam and date, and your weak chapters. Your name setting is not added.
  OpenRouter passes this on to the model's host. "Ask before sending files" is **off** by default.
- **Provider setup:** listing or testing models sends your key; a test sends a tiny red square.
- **Research:** your question goes to the research provider; search terms and page titles go to
  Wikipedia and Wikibooks; page text, quotes and follow-ups go to that provider.
- **Weather** (once you set a city): the city, then its coordinates, go to open-meteo.com, including
  when the home screen loads.
- **Google Lens:** the region you select goes to Google as soon as the search starts, through your
  browser, and may be linked to the Google account signed in there. If that fails, the picture is
  copied and Google is opened; it is sent when you paste.
- **Links** you click open in your browser. `install.sh` downloads packages from Arch and PyPI.

Requests name the program or library making them; Anthropic's library also sends your operating system,
CPU type and Python version. An Ollama server on another computer used over `http://` receives your
content **unencrypted**. Plugins you enable can do anything your account can; they are not covered here.

**Age.** Gemini and OpenRouter require users to be 18 or older. Answering "under 18" blocks both and
adds a line to each request asking for age-appropriate answers. The answer is self-declared and nothing
checks it. Google's terms also forbid Gemini in any app likely to be used by under-18s, so it is the
owner's risk to offer it in a study app at all. Under Google's terms the free tier uses what you send
and receive to improve its products, and people may read it: send nothing personal or sensitive. The
paid tier is not used that way, but is logged for a while to detect abuse.

The authors receive nothing: there is no Newton server, no analytics and no ads.

## Deleting
- **Delete everything** (in Settings) clears database records and their search index, attachments,
  automatic backups and every Newton key in the keyring. It keeps the log, autostart entry, your own
  backups and exports. Automatic backups are switched on again afterwards.
- `./uninstall.sh --purge`, after you type DELETE, removes the data, cache and log folders and all
  Newton keys in the keyring. Without `--purge`, data and keys stay.
- **Manual backups** go to `~/Documents` (or your home folder). Restoring makes another one there first.
  Neither delete option removes these or exported files: delete them yourself.
  Restore only your own backups.
- Overwriting cannot reach copies your disk or filesystem keeps on its own, such as snapshots.

Data already sent stays subject to the provider's or Google's rules. Do not capture other people's
names, faces or messages, or any passwords or addresses.
