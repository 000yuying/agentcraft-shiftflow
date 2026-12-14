"""共用工作區格式與求解轉換；允許空白及尚未可行的草稿。"""
from datetime import date, timedelta
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints, field_validator, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
TypeName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=69)]
Count = Annotated[StrictInt, Field(ge=0, le=100)]


class Record(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Worker(Record):
    code: Annotated[str, StringConstraints(pattern=r"^E-[0-9]{3,6}$")] | None = None
    name: Name
    max: Count
    types: Annotated[list[TypeName], Field(max_length=14)]
    days: Annotated[list[Annotated[StrictInt, Field(ge=0, le=6)]], Field(max_length=7)]

    @model_validator(mode='after')
    def unique(self):
        if len(set(self.types)) != len(self.types) or len(set(self.days)) != len(self.days):
            raise ValueError('可用班別與星期不可重複')
        return self


class ShiftType(Record):
    name: TypeName
    time: Name
    color: Literal['early', 'mid', 'late', 'amber', 'rose']


class Workspace(Record):
    start: str
    workers: Annotated[list[Worker], Field(max_length=100)]
    types: Annotated[list[ShiftType], Field(max_length=14)]
    demand: Annotated[dict[str, Count], Field(max_length=98)]

    @field_validator('start')
    @classmethod
    def valid_date(cls, value):
        day = date.fromisoformat(value)
        if day.isoformat() != value:
            raise ValueError('日期格式不正確')
        day + timedelta(days=6)
        return value

    def days(self):
        return [(date.fromisoformat(self.start) + timedelta(days=i)).isoformat() for i in range(7)]

    @model_validator(mode='after')
    def references(self):
        names = {t.name for t in self.types}
        if len(names) != len(self.types) or len({w.code or w.name for w in self.workers}) != len(self.workers):
            raise ValueError('名稱不可重複')
        if any(not set(w.types) <= names for w in self.workers):
            raise ValueError('員工班別不存在')
        keys = {f'{day}_{name}' for day in self.days() for name in names}
        if not self.demand.keys() <= keys:
            raise ValueError('需求必須對應本週日期及班別')
        return self

    def payload(self):
        shifts = [{'id': f'{day}_{t.name}', 'date': day, 'demand': self.demand.get(f'{day}_{t.name}', 0)}
                  for day in self.days() for t in self.types]
        return {'shifts': shifts, 'workers': [
            {'id': w.code or w.name, 'max_shifts': min(w.max, len(shifts)), 'available': [s['id'] for s in shifts
             if s['id'][11:] in w.types and date.fromisoformat(s['date']).weekday() in w.days]}
            for w in self.workers]}


class WorkspaceWrite(Record):
    workspace: Workspace
    generate: bool = Field(default=False, strict=True)
