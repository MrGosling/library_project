from datetime import date
from typing import Literal

from pydantic import BaseModel


ReportPeriod = Literal['week', 'month', 'year']


class KPISummary(BaseModel):
    period: ReportPeriod
    new_readers: int
    completed_books: int
    avg_rating: float | None


class ReadingChartData(BaseModel):
    date: date
    total: int


class TopBook(BaseModel):
    book_id: int
    title: str
    read_count: int


class CategoryReadings(BaseModel):
    category: str
    completed_books: int
    avg_rating: float | None
