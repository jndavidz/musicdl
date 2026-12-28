'''Benchmark result schema: one JSON object per measured case attempt.'''
from dataclasses import asdict, dataclass, field

STATUSES = (
    'ok', 'degraded', 'failed', 'timeout', 'rate_limited',
    'unsupported', 'gated', 'skipped',
)


@dataclass
class Measurement:
    suite: str
    case: str
    source: str = ''
    status: str = 'failed'
    elapsed_ms: float | None = None
    attempt: int = 1
    http_status: int | None = None
    code: int | None = None
    parser: str | None = None
    quality: str | None = None
    cached: bool | None = None
    ext: str | None = None
    size_bytes: int | None = None
    ttfb_ms: float | None = None
    throughput_mibps: float | None = None
    sample_bytes: int | None = None
    magic: str | None = None
    detail: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError(f'unknown benchmark status: {self.status}')

    def to_dict(self) -> dict:
        return asdict(self)
