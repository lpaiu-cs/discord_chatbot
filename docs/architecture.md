# Architecture

This project is a Discord transport/runtime/eval layer with a pluggable brain backend.

```text
Discord Gateway / Slash Command
  -> Discord Runtime
  -> Event Mapper
  -> BrainRequest
  -> BrainProvider Interface
       -> MockBrainProvider
       -> HttpBrainProvider
       -> Future CogbotBrainProvider
  -> BrainResponse
  -> ReplyFormatter
  -> Discord Reply
  -> JSONL Eval Logger
```

## Runtime Boundaries

The Discord runtime owns Discord connection lifecycle, slash commands, conservative message-event policy, response chunking, and turn logging.

The event mapper only converts Discord-shaped objects into `BrainRequest`. It does not call providers, run memory logic, or implement persona behavior.

The brain provider interface owns backend calls through:

- `health() -> BrainHealth`
- `chat(request: BrainRequest) -> BrainResponse`

The eval logger records each turn as JSONL with privacy protection.

## Provider Boundary

The core bot supports:

- `MockBrainProvider` for Discord runtime validation.
- `HttpBrainProvider` for replaceable external brain servers.

`CogbotBrainProvider` is intentionally not implemented in this phase. Cogbot should be connected later as an independent backend, preferably over HTTP.
