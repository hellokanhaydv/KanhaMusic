<div align="center">

<h2>🎵 KanhaMusic</h2>

<b>Telegram Group Calls Streaming Bot</b><br>
Supports YouTube, Spotify, Resso, Apple Music, SoundCloud and M3U8 links.

<a href="https://github.com/hellokanhaydv/KanhaMusic/stargazers">
    <img src="https://img.shields.io/github/stars/hellokanhaydv/KanhaMusic?color=blueviolet&logo=github&logoColor=white&style=for-the-badge" alt="Stars"/>
</a>
<a href="https://github.com/hellokanhaydv/KanhaMusic/network/members">
    <img src="https://img.shields.io/github/forks/hellokanhaydv/KanhaMusic?color=blueviolet&logo=github&logoColor=white&style=for-the-badge" alt="Forks"/>
</a>
<a href="https://github.com/hellokanhaydv/KanhaMusic/blob/main/LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"/>
</a>
<a href="https://www.python.org/">
    <img src="https://img.shields.io/badge/Written%20in-Python-blue?style=for-the-badge&logo=python" alt="Python"/>
</a>

<br><br>

KanhaMusic lets you stream audio and video playback into Telegram group video chats.<br>
Built with Python, Pyrogram, and Py-TgCalls.

<br><br>

<a href="https://railway.com/new?repo=https://github.com/hellokanhaydv/KanhaMusic">
    <img src="https://img.shields.io/badge/Deploy%20On%20Railway-0B0D0E?style=for-the-badge&logo=railway&logoColor=white" alt="Deploy on Railway"/>
</a>
<a href="https://dashboard.heroku.com/new?template=https://github.com/hellokanhaydv/KanhaMusic">
    <img src="https://img.shields.io/badge/Deploy%20On%20Heroku-black?style=for-the-badge&logo=heroku&logoColor=white" alt="Deploy on Heroku"/>
</a>

</div>

<hr>

<h2>🔥 Features</h2>

- 🎧 Stream audio in real time to Telegram group video chats.
- 🌐 Supports YouTube, Spotify, Apple Music and SoundCloud.
- ⚡ Advanced queue management with auto-play.
- ⚙️ Local, VPS, Heroku and Railway deployment options.
- ❤️ Built with Python.

<hr>

<h2>☁️ Deployment</h2>

<details>
    <summary><h3>🚂 Deploy to Railway</h3></summary>

> Click the button below to open the Railway deployment page.<br>

<a href="https://railway.com/new?repo=https://github.com/hellokanhaydv/KanhaMusic">
    <img src="https://img.shields.io/badge/Deploy%20On%20Railway-0B0D0E?style=for-the-badge&logo=railway&logoColor=white" alt="Deploy on Railway"/>
</a>

- Connect your GitHub account.
- Configure the required environment variables from `sample.env`.
- Deploy the service.

</details>

<details>
    <summary><h3>🟣 Deploy to Heroku</h3></summary>

> Click the button below to deploy on Heroku.<br>

<a href="https://dashboard.heroku.com/new?template=https://github.com/hellokanhaydv/KanhaMusic">
    <img src="https://img.shields.io/badge/Deploy%20On%20Heroku-black?style=for-the-badge&logo=heroku&logoColor=white" alt="Deploy on Heroku"/>
</a>

</details>

<details>
    <summary><h3>🐧 Local / VPS Setup</h3></summary>

<h4>Linux / macOS</h4>

```bash
git clone https://github.com/hellokanhaydv/KanhaMusic.git
cd KanhaMusic

# Install uv
curl -Ls https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

# Install dependencies
uv sync --frozen

# Configure environment variables
mv sample.env .env
# Edit .env with your credentials

# Start the bot
bash start
```

<h4>🪟 Windows (PowerShell)</h4>

```powershell
git clone https://github.com/hellokanhaydv/KanhaMusic.git
cd KanhaMusic

# Install uv
irm https://astral.sh/uv/install.ps1 | iex

# Install dependencies
uv sync --frozen

# Configure environment variables
mv sample.env .env
# Edit .env with your credentials

# Start the bot
uv run python -m anony
```

> ⭐ You can also use Git Bash or WSL to run `bash start`.

</details>

<hr>

<h2>✔️ Prerequisites</h2>

- <a href="https://www.python.org/">Python 3.11+</a>
- <a href="https://deno.com/">Deno</a>
- <a href="https://ffmpeg.org/">FFmpeg</a>
- <a href="https://github.com/hellokanhaydv/KanhaMusic/blob/main/sample.env">Required environment variables</a>

<hr>

<h2>⚙️ Configuration</h2>

Edit <code>.env</code> or set variables in your hosting environment.

<details>
    <summary>📝 Example environment variables</summary>

```env
API_ID=123456
API_HASH=abcdef1234567890
BOT_TOKEN=123456:ABC-DEF
OWNER_ID=123456789
LOGGER_ID=-1001234567890
MONGO_URL=mongodb+srv://
SESSION=your_session_string
```

> Check <a href="https://github.com/hellokanhaydv/KanhaMusic/blob/main/config.py">config.py</a> for all available options.

</details>

<hr>

<h2>🧐 Usage</h2>

1. Add the bot to your Telegram group.
2. Promote it to admin with invite users permission.
3. Use commands in the chat to control playback.

<details>
    <summary>📜 Commands overview</summary>

<pre>
/play [song name or link] -> Play audio
/vplay [song name or link] -> Play video
/pause -> Pause playback
/resume -> Resume playback
/skip -> Skip to next track
/stop -> Stop playback
/seek -> Seek the stream
/queue -> Show queue
</pre>

</details>

<hr>

<h2>❤️ Contributing</h2>

Contributions are welcome!

1. Fork the <a href="https://github.com/hellokanhaydv/KanhaMusic">repository</a>.
2. Create your branch: <code>git checkout -b feature/new</code>.
3. Commit changes: <code>git commit -m 'New feature'</code>.
4. Push: <code>git push origin feature/new</code>.
5. Open a Pull Request.

<hr>

<h2>🗒️ License</h2>

See the <a href="https://github.com/hellokanhaydv/KanhaMusic/blob/main/LICENSE">LICENSE</a> file for details.

<hr>

<h2>🤞 Updates and support</h2>

- <a href="https://t.me/Kanha_Beats">Kanha Beats</a>
- <a href="https://github.com/hellokanhaydv/KanhaMusic">GitHub Repository</a>

<hr>

<h2>👀 Acknowledgements</h2>

- Forked from <a href="https://github.com/TEAM-KRITI/annon">TEAM-KRITI/annon</a>.
- Inspired by other open-source Telegram music bots.
- Thanks to all the <a href="https://github.com/hellokanhaydv/KanhaMusic/graphs/contributors">contributors</a>.

<hr>

<div align="center">

⭐ Enjoying the tunes? <b>Star the repo</b> — feedback keeps the rhythm going!

<br><br>

<a href="https://github.com/hellokanhaydv/KanhaMusic">
    <img src="https://img.shields.io/badge/KanhaMusic-GitHub-blueviolet?style=for-the-badge&logo=github" alt="GitHub"/>
</a>

</div>
