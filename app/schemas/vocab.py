from pydantic import BaseModel
class VocabBookCreate(BaseModel):
    name:str
class VocabBookResponse(BaseModel):
    id:int
    name:str
class MessageResponse(BaseModel):
    message:str


class PhraseBookResponse(BaseModel):
    id: int
    name: str
