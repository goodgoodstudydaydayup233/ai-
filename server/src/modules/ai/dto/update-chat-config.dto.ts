import { ApiPropertyOptional } from '@nestjs/swagger';
import { Type } from 'class-transformer';
import {
  IsArray,
  IsBoolean,
  IsIn,
  IsInt,
  IsNumber,
  IsOptional,
  IsString,
  Max,
  MaxLength,
  Min,
  ValidateNested,
} from 'class-validator';
import { WebProviderPickDto } from './create-chat-config.dto';

/** 更新 AI 助手配置请求体（字段可选） */
export class UpdateChatConfigDto {
  @ApiPropertyOptional({ description: 'AI 配置名称', maxLength: 100 })
  @IsOptional()
  @IsString()
  @MaxLength(100)
  name?: string;

  @ApiPropertyOptional({ description: '人设/系统提示词', maxLength: 20000 })
  @IsOptional()
  @IsString()
  @MaxLength(20000)
  system_prompt?: string;

  @ApiPropertyOptional({ description: '记忆上下文轮数（0 表示不记忆）' })
  @IsOptional()
  @IsInt()
  @Min(0)
  @Max(50)
  memory_rounds?: number;

  @ApiPropertyOptional({ description: '关联知识库 ID 列表', type: [Number] })
  @IsOptional()
  @IsArray()
  @IsInt({ each: true })
  kb_ids?: number[];

  @ApiPropertyOptional({ description: '是否启用长期记忆' })
  @IsOptional()
  @IsBoolean()
  has_long_memory?: boolean;

  @ApiPropertyOptional({ description: '记忆抽取频率（每 N 轮对话异步抽取一次）' })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(100)
  memory_extract_interval?: number;

  @ApiPropertyOptional({ description: '记忆是否按用户隔离（0-共享 1-隔离）' })
  @IsOptional()
  @IsBoolean()
  memory_isolated?: boolean;

  @ApiPropertyOptional({ description: '记忆保留天数（0=永久保留）' })
  @IsOptional()
  @IsInt()
  @Min(0)
  @Max(3650)
  memory_retention_days?: number;

  // ============ 检索配置（RAG 召回模式） ============
  @ApiPropertyOptional({ description: '知识库检索条数（top-k）' })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(50)
  kb_top_k?: number;

  @ApiPropertyOptional({ description: '知识库检索是否语义扩充（多查询召回）' })
  @IsOptional()
  @IsBoolean()
  kb_expansion?: boolean;

  @ApiPropertyOptional({ description: '知识库检索语义扩充次数' })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(10)
  kb_expansion_times?: number;

  @ApiPropertyOptional({ description: '知识库回答是否返回参考文件地址' })
  @IsOptional()
  @IsBoolean()
  kb_citations?: boolean;

  @ApiPropertyOptional({ description: '记忆召回条数（top-k）' })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(50)
  memory_top_k?: number;

  @ApiPropertyOptional({ description: '记忆召回是否语义扩充' })
  @IsOptional()
  @IsBoolean()
  memory_expansion?: boolean;

  @ApiPropertyOptional({ description: '记忆召回语义扩充次数' })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(10)
  memory_expansion_times?: number;

  @ApiPropertyOptional({ description: '对话是否启用联网搜索' })
  @IsOptional()
  @IsBoolean()
  web_search?: boolean;

  @ApiPropertyOptional({ description: '联网搜索返回条数（1-10；不设置=取搜索配置条数，传 null 清除）', type: Number, nullable: true })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(10)
  web_top_k?: number | null;

  @ApiPropertyOptional({ description: '联网搜索服务商选择（传 [] 清除，恢复默认逻辑）', type: [WebProviderPickDto] })
  @IsOptional()
  @IsArray()
  @ValidateNested({ each: true })
  @Type(() => WebProviderPickDto)
  web_providers?: WebProviderPickDto[];

  @ApiPropertyOptional({ description: '对话是否返回思考内容' })
  @IsOptional()
  @IsBoolean()
  show_thinking?: boolean;

  @ApiPropertyOptional({ description: '对话是否返回联网搜索来源链接' })
  @IsOptional()
  @IsBoolean()
  web_citations?: boolean;

  @ApiPropertyOptional({ description: '联网搜索失败时是否返回错误与解释' })
  @IsOptional()
  @IsBoolean()
  web_error_feedback?: boolean;

  @ApiPropertyOptional({ description: '开场白', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  greeting?: string;

  @ApiPropertyOptional({ description: '生成温度（0-2）' })
  @IsOptional()
  @IsNumber()
  @Min(0)
  @Max(2)
  temperature?: number;

  @ApiPropertyOptional({ description: '最大输出 token 数' })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(8192)
  max_tokens?: number;

  @ApiPropertyOptional({ description: '是否设为默认配置' })
  @IsOptional()
  @IsBoolean()
  is_default?: boolean;

  @ApiPropertyOptional({ description: '状态: 0-启用 1-停用' })
  @IsOptional()
  @IsIn(['0', '1'])
  status?: string;

  @ApiPropertyOptional({ description: '备注', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  remark?: string;
}
