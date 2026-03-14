from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class ScoreItem(BaseModel):
    label: str = Field(..., description="分数项名称")
    score: float = Field(..., description="分数数值")


class GenerateRequest(BaseModel):
    title: str = Field(default="示例报告", description="PDF 标题")
    name: Optional[str] = Field(default=None, description="用户姓名或对象名称")
    subtitle: Optional[str] = Field(default=None, description="副标题/描述")
    image_url: Optional[str] = Field(default=None, description="图片地址，支持 http/https、file://、data:image/...、或项目内相对路径")
    scores: List[ScoreItem] = Field(default_factory=list, description="分数列表")
    radar_option: Optional[Dict[str, Any]] = Field(default=None, description="pyecharts 雷达图配置（近似 ECharts Option）")
    chord_option: Optional[Dict[str, Any]] = Field(default=None, description="pyecharts 和弦关系图配置（包含 nodes、links、categories）")
    review_text: Optional[str] = Field(default=None, description="综合分析文本")
    analysis_text: Optional[str] = Field(default=None, description="因子分析详细文本")
    evaluation_chord_option: Optional[Dict[str, Any]] = Field(default=None, description="测评关系图配置（可选）")


class GenerateResponse(BaseModel):
    download_url: str
    filename: str


class SimpleGenerateRequest(BaseModel):
    grades: list = Field(..., description="")
    times: float = Field(..., description="")
    user_ids: str = Field(default="", description="")

class GroupStudyGenerateRequest(BaseModel):
    user_ids: str = Field(..., description="用户ID列表，可以包含换行、逗号、顿号、分号等分隔符")