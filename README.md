# agentic-marketplace

Personal [Claude Code](https://claude.com/claude-code) plugin marketplace (`alex0ptr`).

## Install

```
/plugin marketplace add alex0ptr/agentic-marketplace
/plugin install annotate-review@alex0ptr
/plugin install plainify@alex0ptr
```

## Plugins

| Plugin | Description |
|---|---|
| [annotate-review](plugins/annotate-review) | *Experimental.* `/annotate-review`: review a change and get an HTML review report plus an annotated hunk terminal session. |
| [plainify](plugins/plainify) | Remove the formulaic essay register that reads as AI-written from German and English text, and write without it. |

## Layout

```
.claude-plugin/marketplace.json   marketplace manifest
plugins/<name>/                   one directory per plugin
```

## License

[MIT](LICENSE). Third-party notices live in each plugin directory.
