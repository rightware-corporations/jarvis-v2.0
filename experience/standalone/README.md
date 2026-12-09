# JARVIS — Issa Personal Edition | Experience DEV 0.1

Independent, responsive, vanilla HTML/CSS/JS frontend. Node built-ins only; no npm install, no packages or lockfile changes. Run npm test, then npm run dev. Port 5173, loopback, forward privately in Codespaces. Stop with Ctrl+C in the DEV terminal only.

Implemented: real client-side navigation (seven environments), animated abstract Presence with reduced motion, personal brand, responsive workspace, session-only draft editing/copying, links to the known authenticated native chat route. No fake runtime status, data or voice. Local ambient motion is explicitly not audio-reactive. The links open the existing application; they do not transmit the draft or tokens. Set JARVIS_RUNTIME_ORIGIN to the existing HTTPS origin without path/query/token if needed.

Not yet integrated: direct conversation, streaming, voice, actual project/document data, memory, tool/agent calls, operational statuses, permissions. Existing native frontend remains operational. No proxy/auth bypass, direct backend changes, MCP/skill changes, or deployment. Next: verify native public route contracts with Front A and design a supported authentication/session integration before connecting. This dev preview is not a client-ready delivery. The source recovery blocker persists.
