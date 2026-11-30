# Model research gate

This gate is not met. No model was selected or downloaded.

Ollama, if it is later installed, would serve or import weights. It would not train them. A Modelfile is runtime configuration. LoRA would be a separate training step on reviewed examples, and it would not create a foundation model.

| Milestone | Status here |
|---|---|
| L0 local inference | Unknown. This Mac has no confirmed Ollama service, and no model was pulled. |
| L1 personal system | In progress in application code: memory, Python answers, and a SearXNG search slot. |
| L2 adapter | Not started. No reviewed training set and no held-out gain. |
| L3 continued pretraining | Not proposed. |
| L4 from-scratch weights | Not proposed. Personal chats are not a general corpus. |

The held-out checks in `app/brain/heldout.py` stay out of the training export. A later adapter has to beat those checks, and the memory and tool contracts stay the same.
