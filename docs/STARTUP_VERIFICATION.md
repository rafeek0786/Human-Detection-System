# Startup verification — 12 December 2026

## Human-Detection-System

The existing single `python scripts/start.py` command is preserved. The private-environment command in the README does not change. The launcher prints `Starting application...`, reserves an exclusive loopback listener, waits for its own server and a valid HTTP200 `/api/health` response with `status: ready`, then prints `Application running successfully: http://127.0.0.1:8604` and requests the Windows default external browser. Uvicorn remains in the main thread for native Ctrl+C handling. It does not launch a Node development server.

Windows uses the operating system URL association (`os.startfile`), bypassing the `BROWSER` environment override used by some integrated editors. Browser failure leaves the healthy server running and displays the URL plus error type/Windows error code. It never reports a failed health check as successful. Default startup deadline is90seconds; a timeout stops the new server and releases its listener. A busy port fails before API import and does not stop or open another running instance.

## Executed evidence

- **28 focused launcher regressions passed in each of the five project environments.** The identical launcher includes explicit protection against opening the browser while shutdown starts or races with a health response. Tests cover health gating/bounds/transport errors, browser timing/default Windows association, browser-denied fallback, duplicate binding, missing build/dependencies, invalid options, startup exceptions, foreground execution and interrupt cleanup.
- This application's **actual compiled homepage and health endpoint returned HTTP200** on an isolated test port, with the expected terminal messages. A second real launcher on that port was rejected; the first remained healthy. Console interruption stopped only the owned test process and released its listener. No user server was stopped.
- All five applications passed the same real process checks. Human Detection additionally passed a same-port restart. A literal Ctrl+C in an owned foreground test terminal also released its listener; the PTY reported the native Windows control-C exit. Controlled process-group tests exercised the ordinary Python interrupt handler and graceful cleanup separately.
- Real failure fixtures verified that a never-ready health endpoint times out and a missing ASGI module fails clearly; both release their owned port. A `python -S` check verified the missing-dependency message without uninstalling anything.
- The operator confirmed that the Windows handoff opens **Chrome externally**. The one-time fixed-URL diagnostic did not start a server, so its connection-refused page did not verify startup. Actual browser launching from the restricted tool process was denied with Windows error5. The health-before-browser sequence and fallback are regression-tested; external window visibility for all five automatic launches was not independently observed.
- The first integration harness invocation omitted the script directory from its `runpy` path. The harness was corrected; the production single-command invocation was unchanged. All final process checks above passed.

## Preservation and usage

Loopback binding and disabled proxy-header trust are preserved. No UI, frontend source/build, API authorization, model, threshold, account, database or private-storage guard changed. No dependency was installed and no application or model was rebuilt/retrained. Existing browser-audit launch commands now pass `--no-browser` so automated checks do not open unintended external tabs. This opt-out is available for automation; the normal startup command opens the browser automatically.

Keep the terminal open while using the application. Press Ctrl+C there to stop it. An already-running older instance must be stopped and started with the same command to load the improved launcher; the launcher never kills or replaces it automatically.
