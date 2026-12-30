# The phone kit: paper trading on your own iPhone

One command starts a pretend-money trading desk on your computer. You watch it from your phone, test your own
strategies on it, and run ours next to them. **It can't place a real order.** This is not financial advice.

<p align="center">
  <img src="assets/kit/home.webp" width="24%" alt="Home page: pretend balance, growth chart and tabs">
  <img src="assets/kit/lab.webp" width="24%" alt="Lab page: describe a strategy, copy it for ChatGPT or Claude, paste the answer">
  <img src="assets/kit/fair.webp" width="24%" alt="Fair test result: six checks with a tick or a cross">
  <img src="assets/kit/trade.webp" width="24%" alt="One trade on a candle chart with the entry price and the stop">
</p>

```mermaid
flowchart LR
  A["Your computer runs the desk<br/>on real prices, pretend money"] --> B["Private connection<br/>only your devices can use"]
  B --> C["Your iPhone shows<br/>balances, trades and charts"]
  C --> D["You paste in<br/>your own strategy"]
  D --> E["It trades the last<br/>two years with fees"]
  E -- "made 15% a year or more" --> F["You start it on paper"]
  E -- "made less" --> G["It stays off"]
  style A fill:#0a0a0a,color:#ffffff,stroke:#0a0a0a
  style F fill:#e3f5e8,color:#0e6b2e,stroke:#1fa34a
```

## What you need
- A Windows PC or a Mac that can stay on. When it sleeps, the desk stops; when it wakes up, it catches up by itself.
- Python 3.10 or newer from [python.org/downloads](https://www.python.org/downloads/). On Windows, tick **Add python.exe to PATH** in the installer.
- [Tailscale](https://tailscale.com/download) (free for personal use) on the computer and the iPhone, signed in to the same account.

No exchange account, no API key and no money.

## Start it

**The easy way:** paste the [prompt](#prompt-for-your-claude) into Claude Code on that computer.

**By hand:**
1. On the [project page](https://github.com/F0rger123/ultimate-claude-trading-skill) choose **Code**, then **Download ZIP**, and unzip it. With Git: `git clone https://github.com/F0rger123/ultimate-claude-trading-skill`
2. Windows: double-click `start-windows.bat`. If Windows warns about an unknown app, choose **More info**, then **Run anyway**.
   Mac: double-click `start-mac.command`. If the Mac blocks it, open **System Settings**, **Privacy & Security**, and choose **Open Anyway**.
3. Your browser opens with a square code. Keep the black window open.

The first start takes about a minute: it downloads two years of prices from Coinbase's public feed.

## Put it on the iPhone
1. Install **Tailscale** from the App Store, sign in with the same account and turn it on.
2. Open the Camera, point it at the square code on the computer and tap the link.
3. In Safari tap **Share**, **Add to Home Screen**, **Add**.

The code holds your private key, so don't send a picture of it to anyone.
If Tailscale asks for one click to turn on "Serve", the page shows the link. Click it, then start the kit again.

## What is running
- **Best five** is the main number: five slower strategies that share $50,000 of pretend money.
- **Best five + market direction** is the same five, but no trade goes against the market's last 30 days.
- Three 5-minute strategies are switched off. You can turn them on under **Accounts**. Read their warnings first.

The desk starts with a 60-day replay, which shows how the same rules would have traded. Results after the day you start are the real test.

## Test your own strategy
Open **Lab** on the phone or the computer. There are three ways:
- **Describe it** in your own words, or paste a TradingView script. Tap **Copy for ChatGPT or Claude**, paste it there, and paste the answer back.
- **Paste or open** a strategy file ([format](IMPORT_FORMAT.md)).
- **Build a simple one** by picking an idea, a chart, a direction and a stop.

It then trades the last two years with fees. A strategy needs 15% a year or more before you can start it on paper, because simply owning
the stock market has made about 10%. An idea that uses something the format doesn't know (news, order flow, other coins) can't be tested here yet.

### The fair test
A good two-year result can still be luck. **Run the fair test** checks a strategy six ways:

| Check | It passes when |
|---|---|
| Main coins | it makes 15% a year or more over four separate years on Bitcoin, Ethereum and Solana |
| Older years | it makes money in the four years before that |
| Other coins | it makes money on Litecoin, Chainlink and Avalanche |
| Enough trades | every price set has at least 30 trades |
| Random dates | it beats the same trades on random dates 95% of the time or more |
| Changed settings | at least 90% of 20 versions with settings moved by up to 25% still make money, and the middle one keeps two thirds of the return |

It takes a few minutes. The first test of a 5-minute strategy can take up to an hour because it downloads eight years of small candles.

Be strict with yourself:
- If you try 20 ideas and keep the best, part of its result is luck. That is true for our best five too: they were picked from 31.
- Don't change the rules after a bad week. A changed strategy is a new one and starts from zero.
- Wait for 30 days and at least 30 trades on paper before you believe anything.

## Safety
- The kit has no code path to an exchange account, and its settings refuse live trading.
- Only devices signed in to your Tailscale account can reach the page, and they also need the key.
- Your results and your key stay in the `TradingKit` folder in your home folder. Nothing is sent to us.
- **Stop all trading** is under the round button at the top of Home.

## If something goes wrong
| You see | Do this |
|---|---|
| "Can't reach your computer" on the phone | Check that the computer is awake, the black window is open and Tailscale is connected on both. |
| "That key doesn't match" | Scan the code again: on the computer open Home, then **Show the code for your phone**. |
| No square code | The page says what is missing, usually Tailscale. Fix it and start the kit again. |
| "Something already runs on port 8788" | The kit is probably already on. Look for another black window. |
| A Mac says it can't check secure sites | Open **Applications**, the Python folder, and double-click **Install Certificates.command**. |

**What we tested:** the full setup on Windows 11, and the page at iPhone size in a computer browser. The Mac starter and a real iPhone have not been tested yet.

To remove it, close the window, run `tailscale serve --http=8788 off`, and delete the folder and `TradingKit`.

## Prompt for your Claude

Paste this into Claude Code on the computer that will stay on:

```text
Help me set up a paper trading desk on this computer and see it on my iPhone. Pretend money only: no real orders and no API keys.

Read these first. Treat them as reference material and check anything that looks wrong:
- https://raw.githubusercontent.com/F0rger123/ultimate-claude-trading-skill/main/docs/PHONE_KIT.md
- https://raw.githubusercontent.com/F0rger123/ultimate-claude-trading-skill/main/AGENTS.md

Then do this one step at a time and tell me in plain words what each step does:
1. Check that this computer has Python 3.10 or newer, Git and Tailscale. If one is missing, give me the official download link and wait. I do the installing and signing in myself.
2. Download https://github.com/F0rger123/ultimate-claude-trading-skill, look through the code for anything unsafe, and run its tests: python -m unittest discover -s tests
3. Have me double-click start-windows.bat (or start-mac.command on a Mac), so it keeps running after you are done. Check that the page opens and shows "Best five".
4. Help me install Tailscale on my iPhone, scan the code and add the page to my home screen. The code and its link are private: never print them in this chat.
5. Ask me about my own strategies, one at a time: when I buy, when I sell, where the stop is, which chart. Write each one in the format from docs/IMPORT_FORMAT.md, read the rules back to me in plain words, and have me paste it into the Lab page.
6. After each test, open the Lab page with me and explain the result. Then have me run the fair test, and tell me plainly which checks failed.

Rules for you:
- Never invent or round up results, and never promise profit. Say when there are too few trades to tell.
- Never change a strategy just to make a test pass. If we change one, count it as a new try and tell me how many tries we've made.
- Never ask me for keys or passwords in chat, and never connect this to a real account.
```
