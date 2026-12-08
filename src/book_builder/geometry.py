from dataclasses import dataclass

from reportlab.lib.units import inch

from book_builder.models import BookMetadata


@dataclass(frozen=True)
class PageGeometry:
    """Physical page dimensions and margins in points."""

    width: float
    height: float
    margin: float

    @classmethod
    def from_metadata(cls, metadata: BookMetadata) -> "PageGeometry":
        """Create page geometry from book metadata."""
        return cls(
            width=metadata.trim_size.width * inch,
            height=metadata.trim_size.height * inch,
            margin=metadata.margins * inch,
        )

    @property
    def page_size(self) -> tuple[float, float]:
        return self.width, self.height

    @property
    def content_width(self) -> float:
        return self.width - 2 * self.margin

    @property
    def content_height(self) -> float:
        return self.height - 2 * self.margin

    @property
    def left(self) -> float:
        return self.margin

    @property
    def right(self) -> float:
        return self.width - self.margin

    @property
    def bottom(self) -> float:
        return self.margin

    @property
    def top(self) -> float:
        return self.height - self.margin

    @property
    def center_x(self) -> float:
        return self.width / 2

    @property
    def center_y(self) -> float:
        return self.height / 2
