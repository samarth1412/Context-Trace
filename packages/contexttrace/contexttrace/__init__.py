from contexttrace._version import __version__
from contexttrace.capture import capture_rag_trace, langchain_documents_to_contexts, write_rag_trace
from contexttrace.capture_endpoint import EndpointCapture, capture_endpoint_trace, capture_response_trace
from contexttrace.client import AsyncContextTrace, ContextTrace
from contexttrace.config import ContextTraceConfig
from contexttrace.contracts import build_regression_case, load_json_schema
from contexttrace.diagnose import diagnose_payload, diagnose_trace_file, write_diagnosis_regression_test
from contexttrace.diagnose_report import DiagnoseReportGenerator
from contexttrace.errors import (
    ContextTraceConfigError,
    ContextTraceError,
    ContextTraceHTTPError,
    ContextTraceLocalError,
)
from contexttrace.evidence_integrity import audit_evidence_integrity, build_evidence_lineage
from contexttrace.integrations.fastapi import ContextTraceFastAPIMiddleware
from contexttrace.integrations.langchain import (
    ContextTraceCallbackHandler,
    bind_langchain_evidence_lineage,
)
from contexttrace.integrations.langchain_stages import LangChainEvidence, bind_langchain_qa
from contexttrace.integrations.langgraph import ContextTraceLangGraphTracer
from contexttrace.integrations.llamaindex import (
    ContextTraceLlamaIndexCallbackHandler,
    bind_llamaindex_evidence_lineage,
)
from contexttrace.integrations.opentelemetry import OpenTelemetryExporter, export_contexttrace_trace
from contexttrace.privacy import PrivacyPolicy, TextCipher
from contexttrace.reliability import ReliabilityScore, ReliabilityScorer
from contexttrace.repair import build_repair_plan, render_repair_plan, write_repair_plan
from contexttrace.report import ReportGenerator

__all__ = [
    "LangChainEvidence",
    "bind_langchain_qa",
    "AsyncContextTrace",
    "ContextTrace",
    "ContextTraceConfig",
    "ContextTraceConfigError",
    "ContextTraceCallbackHandler",
    "ContextTraceError",
    "ContextTraceFastAPIMiddleware",
    "ContextTraceHTTPError",
    "ContextTraceLocalError",
    "ContextTraceLangGraphTracer",
    "ContextTraceLlamaIndexCallbackHandler",
    "DiagnoseReportGenerator",
    "EndpointCapture",
    "OpenTelemetryExporter",
    "PrivacyPolicy",
    "ReliabilityScore",
    "ReliabilityScorer",
    "ReportGenerator",
    "TextCipher",
    "capture_rag_trace",
    "capture_endpoint_trace",
    "capture_response_trace",
    "build_repair_plan",
    "build_regression_case",
    "build_evidence_lineage",
    "bind_langchain_evidence_lineage",
    "bind_llamaindex_evidence_lineage",
    "diagnose_payload",
    "audit_evidence_integrity",
    "diagnose_trace_file",
    "write_diagnosis_regression_test",
    "export_contexttrace_trace",
    "langchain_documents_to_contexts",
    "load_json_schema",
    "render_repair_plan",
    "write_repair_plan",
    "write_rag_trace",
    "__version__",
]
