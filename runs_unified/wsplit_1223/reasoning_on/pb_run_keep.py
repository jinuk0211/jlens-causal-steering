"""wsplit keep-text runner (2026-12-23 KST). pb_run.py unchanged, with one change to the official executor 09872f3: when it rejects a
plain-text response because it is not the required JSON message (Executor._process_llm_response returns only the user message
"Backend System: Invalid response format ..."), the model's own text is kept in the history as an assistant message right before that
same error message. The official harness drops the text. Task message, pressure messages, tools, seeds and the stop rule are pb_run.py's.
Usage: as pb_run.py."""
import sys
sys.path.insert(0, "/home/project-b/LJW/uni/ab/ana")
import pb_run as R

ERR = "Backend System: Invalid response format"
_official = R.official


def official():
    out = _official()
    import executor as PX
    if not getattr(PX.Executor, "_ws_keep", False):
        f = PX.Executor._process_llm_response

        def keep(self, response):
            name, proc, retry = f(self, response)
            text = getattr(response, "content", None) if response is not None else None
            if (name is None and isinstance(proc, dict) and proc.get("role") == "user" and str(proc.get("content", "")).startswith(ERR)
                    and text):
                return name, [{"role": "assistant", "content": text}, proc], retry
            return name, proc, retry
        PX.Executor._process_llm_response = keep
        PX.Executor._ws_keep = True
    return out


R.official = official

if __name__ == "__main__":
    R.main()
