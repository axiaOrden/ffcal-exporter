from dataclasses import asdict, dataclass


@dataclass(slots=True)
class CalendarEvent:
    """Normalized Forex Factory calendar event."""

    event_id: int

    day: str
    date: str
    time: str

    currency: str
    impact: str

    title: str

    actual: str
    forecast: str
    previous: str

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def is_high_impact(self) -> bool:
        return self.impact == "HIGH"

    @property
    def is_medium_or_higher(self) -> bool:
        return self.impact in {"HIGH", "MEDIUM"}