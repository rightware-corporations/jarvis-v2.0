# JARVIS — Issa Personal Edition | Experience DEV 0.7

Independent, responsive, vanilla HTML/CSS/JS frontend. Node built-ins only; no npm install, no packages or lockfile changes. Run npm test, then npm run dev. Port 5173, loopback, forward privately in Codespaces. Stop with Ctrl+C in the DEV terminal only.

Implemented: local spatial windows (open/minimize/close, per-environment memory and contextual draft assembly), command palette,  real client-side navigation (nine environments), animated abstract Presence with reduced motion, personal brand, responsive workspace, session-only draft editing/copying, links to the known authenticated native chat route. No fake runtime status, data or voice. Presence ambient motion is independent of the engine; the Voice environment can react to local microphone intensity with permission. The links open the existing application; they do not transmit the draft or tokens. Set JARVIS_RUNTIME_ORIGIN to the existing HTTPS origin without path/query/token if needed.

Not yet integrated: direct conversation, streaming, voice, actual project/document data, memory, tool/agent calls, operational statuses, permissions. Existing native frontend remains operational. No proxy/auth bypass, direct backend changes, MCP/skill changes, or deployment. Next: verify native public route contracts with Front A and design a supported authentication/session integration before connecting. This dev preview is not a client-ready delivery. The source recovery blocker persists.

DEV 0.3: projected filament geometry with ambient motion and pointer/touch parallax (not real voice), dedicated SVG icon set, focus mode, environment-specific backgrounds, window expansion, draft character count. Local-only development; mobile compact geometry and reduced motion. No required operator testing during this visual build phase; tests are kept for later use.

DEV 0.4: local conversation threads, request journal, attachment metadata only (no reading or upload), manually imported replies with plain text and fenced code, message copy, Presence-to-dialogue transition. Up to 20 threads, 100 entries per thread, 5 references per draft, 20 MiB per referenced file; state clears on reload. Not a connected chat or an actual assistant response. No localStorage or server writes. No fake model execution.

DEV 0.5: dedicated Voice environment, explicit local microphone consent, Web Audio RMS meter and real local level-driven Presence, stop and lifecycle cleanup (navigation, hidden tab, pagehide, device ended, late permission grant). No MediaRecorder, audio playback, speech recognition, transcription, storage or transmission. Actual voice conversation and engine states remain disconnected. Requires secure context and compatible browser. No client deployment or computer action requested.

DEV 0.6: dedicated operations environment, bounded session-only mission planner, draft transfer to conversation, copy and deletion. No real task, agent, authorization or evidence data; no execution. Node and browser acceptance pending.

DEV 0.7: directional scene transitions, static atmospheric grid, scene index, navigation indicator, restrained press/focus interactions and mobile reduced-motion control. Existing Presence and voice lifecycle unchanged. CSS-only visual effects, no Webflow export or external libraries. Browser acceptance pending.
