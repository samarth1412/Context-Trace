"""Capture a single request through LangChain document selectors."""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from typing import Any, Iterable, Iterator

from contexttrace.capture import capture_rag_trace, context_to_trace_context
from contexttrace.evidence_integrity import EVIDENCE_METADATA_KEY, _required_text
from contexttrace.integrations._lineage import clone_with_updates
from contexttrace.integrations.langchain import bind_langchain_evidence_lineage
from contexttrace.stages import SCOPES, STAGE_VERSION, assess_stages
from contexttrace.verify.schema import RAGTrace

PARENT = "contexttrace_parent"
START = "contexttrace_start"


def bind_langchain_qa(
    document: Any, *, question: str, answer: str, source_unit_id: str | None = None
) -> Any:
    """Declare the two required fields of a structured Q&A document."""
    return bind_langchain_evidence_lineage(
        document,
        source_document=document,
        source_unit_id=source_unit_id,
        linked_parts=[
            {"id": "question", "role": "question", "text": question},
            {"id": "answer", "role": "answer", "text": answer},
        ],
    )


class LangChainEvidence:
    """Use one recorder per request. Selectors must preserve contexttrace_parent."""

    def __init__(self, documents: Iterable[Any], *, scope: str = "unit") -> None:
        if scope not in SCOPES:
            raise ValueError("scope must be unit or fragment.")
        self._scope = scope
        self._selecting = False
        self._stages: list[dict[str, Any]] = []
        self._sources: dict[str, dict[str, Any]] = {}
        self._documents: list[Any] = []
        for doc in documents:
            context = context_to_trace_context(doc)
            metadata = dict(context.metadata)
            lineage = metadata.pop(EVIDENCE_METADATA_KEY, None)
            if not isinstance(lineage, dict) or lineage.get("source_text") != context.text:
                raise ValueError("Bind each full source document before starting capture.")
            unit = _required_text(lineage.get("source_unit_id"), "source_unit_id")
            if unit in self._sources:
                raise ValueError("Duplicate source_unit_id.")
            self._sources[unit] = deepcopy(lineage)
            metadata[PARENT] = unit
            self._documents.append(clone_with_updates(doc, metadata=metadata))
        if not self._sources:
            raise ValueError("At least one source is required.")

    @contextmanager
    def _selection(self, name: str) -> Iterator[str]:
        if self._selecting:
            raise RuntimeError("Wait for the active selection before reusing this recorder.")
        name = _required_text(name, "stage")
        if name == "source" or any(stage["name"] == name for stage in self._stages):
            raise ValueError("Use a unique stage name other than source.")
        self._selecting = True
        try:
            yield name
        finally:
            self._selecting = False

    def select(self, name: str, selector: Any, *, capture: bool = True) -> list[Any]:
        """Run a callable or Runnable exactly once. An unobserved step remains explicit."""
        with self._selection(name) as stage:
            run = getattr(selector, "invoke", selector)
            return self._record(stage, list(run(deepcopy(self._documents))), capture)

    async def aselect(self, name: str, selector: Any, *, capture: bool = True) -> list[Any]:
        """Await an async callable or Runnable. Failed or cancelled steps can be retried."""
        with self._selection(name) as stage:
            run = getattr(selector, "ainvoke", selector)
            documents = await run(deepcopy(self._documents))
            return self._record(stage, list(documents), capture)

    def _record(self, name: str, documents: list[Any], capture: bool) -> list[Any]:
        outputs = []
        for index, document in enumerate(documents):
            context = context_to_trace_context(document, index=index)
            unit = context.metadata.get(PARENT)
            if not isinstance(unit, str) or unit not in self._sources:
                raise ValueError("Preserve contexttrace_parent on every selected document.")
            fragment = {"source_unit_id": unit, "text": context.text, "context_id": context.id}
            if START in context.metadata:
                fragment["start"] = context.metadata[START]
            outputs.append(fragment)
        self._documents = deepcopy(documents)
        self._stages.append({"name": name, "complete": capture, "outputs": outputs if capture else None})
        return documents

    def trace(
        self,
        *,
        query: str,
        answer: str,
        citations: Iterable[Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> RAGTrace:
        """Freeze the inventory and observations separately from answer-scoring contexts."""
        if self._selecting:
            raise RuntimeError("Wait for the active selection before creating a trace.")
        if not self._stages or not self._stages[-1]["complete"]:
            raise ValueError("Capture the final selection before creating a trace.")
        capture = {
            "schema_version": STAGE_VERSION,
            "scope": self._scope,
            "sources": list(self._sources.values()),
            "stages": self._stages,
        }
        trace = capture_rag_trace(
            query=query,
            answer=answer,
            contexts=deepcopy(self._documents),
            citations=citations,
            metadata={**(metadata or {}), EVIDENCE_METADATA_KEY: deepcopy(capture)},
        )
        assess_stages(trace)
        return trace
