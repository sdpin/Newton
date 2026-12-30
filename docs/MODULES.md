# Module contract

**Python** `newton/modules/<id>/__init__.py`: subclass `newton.core.registry.Module` (id, title, description,
order, migrations = tuple of SQL scripts, api() -> {name: callable(**kwargs) -> JSON}). Auto-discovered.
`self.db` (query/one/scalar/execute/insert/update/delete/transaction), `self.ctx.emit(topic, payload)`,
`self.ctx.settings.get(key)`, `self.ctx.services.get("desktop")` (may be None; `.notify(title, body)`).
Raise `ApiError` for user-facing errors. No Qt imports. Syllabus: `newton.ai.prompts.syllabus()` / `chapter_index()`.
Events in: `chat.answered {conversation_id,message_id,tags}`, `chat.feedback {message_id,value,tags}`
(subscribe with `self.ctx.events.subscribe(fn(topic, payload))`).

**Used by the mascot**
- `tasks.today()` -> open tasks `[{id,title,done,subject}]`; `tasks.set_done(task_id, done)`; emits `tasks.changed`, `tasks.completed`.
- `focus.state()` -> `{running,paused,phase:"work"|"short"|"long",remaining_seconds,label}`; `focus.start/pause/resume/stop()`;
  emits `focus.changed`, `focus.finished`.

**JavaScript** `newton/ui/web/js/views/<id>.js` (+ `css/<id>.css`), plain IIFE, no libraries:
`Newton.view({id,title,icon,order,module,mount(root,arg) -> cleanup})`,
`Newton.widget({id,title,module,order,column:"main"|"side",render(el) -> cleanup})`.
Helpers (read `js/core.js`): api, try, on, go, h, button, field, select, toggle, empty, pageHeader, toast, modal,
confirm, ask, icon, fmt, subjects, subjectMark. No innerHTML with data. Classes in `css/app.css`, colours from `css/tokens.css`.
Nav order: home 10, chat 20, tasks 30, focus 40, study 50, calendar 60, notes 70, settings 999.
