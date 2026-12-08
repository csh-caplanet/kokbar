# kokbar Privacy Policy

Last updated: 2026-10-16

kokbar (the Chrome extension and the `kokbar` receiver) does not collect, sell, or send any data to its authors or to any third party.

## What the extension handles

- **Page address and title** of the local development page you switch kokbar on for.
- **Text you type**, the **elements you point at**, and **screenshots you attach** to a request.
- **Settings**: receiver address, project name, and the list of sites you turned kokbar on for.

## Where it goes

- Requests are sent only to the receiver address you configure — by default `http://127.0.0.1:8790`, a program running on your own computer.
- The receiver writes them to a folder on your computer (`.kokbar/` in your project). Unsent drafts are kept in your browser's local storage and, for screenshots, in `.kokbar/drafts/`.
- Settings are stored in `chrome.storage.local` on your computer.
- The extension runs only on local addresses (`localhost`, `127.0.0.1`, `*.localhost`, `*.test`). It never runs on other websites.

## What we do not do

- No analytics, tracking, advertising, or remote servers.
- No data is transferred off your computer by kokbar. Whatever you do with the saved files afterwards (for example, sharing them with an AI tool) is under your control.

## Deleting data

Delete the `.kokbar/` folder in your project and remove the extension. That removes everything kokbar stored.

## Contact

Open an issue at https://github.com/csh-caplanet/kokbar/issues
