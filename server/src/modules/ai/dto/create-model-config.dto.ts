import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { IsBoolean, IsIn, IsOptional, IsString, MaxLength } from 'class-validator';

/** 创建模型配置请求体（API Key 由 Python 服务端 AES-GCM 加密存储） */
export class CreateModelConfigDto {
  @ApiProperty({ description: '配置别名', maxLength: 100 })
  @IsString()
  @MaxLength(100)
  name: string;

  @ApiProperty({ description: '服务商标识（openai/deepseek/qwen/zhipu/ollama/custom）', maxLength: 50 })
  @IsString()
  @MaxLength(50)
  provider: string;

  @ApiProperty({ description: '模型名，如 gpt-4o、deepseek-chat', maxLength: 100 })
  @IsString()
  @MaxLength(100)
  model_name: string;

  @ApiProperty({ description: 'API Key（明文传输，服务端加密存储）', maxLength: 500 })
  @IsString()
  @MaxLength(500)
  api_key: string;

  @ApiPropertyOptional({ description: 'OpenAI 兼容 Base URL，留空使用服务商默认', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  base_url?: string;

  @ApiPropertyOptional({ description: '是否设为默认模型', default: false })
  @IsOptional()
  @IsBoolean()
  is_default?: boolean;

  @ApiPropertyOptional({ description: '是否支持图片输入（多模态）: 0-否 1-是', default: '0' })
  @IsOptional()
  @IsIn(['0', '1'])
  support_image?: string;

  @ApiPropertyOptional({ description: '状态: 0-启用 1-停用', default: '0' })
  @IsOptional()
  @IsIn(['0', '1'])
  status?: string;

  @ApiPropertyOptional({ description: '备注', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  remark?: string;

  @ApiPropertyOptional({
    description: '作用域：user-用户级（默认）/ shared-共享级（平台公共模型，仅超级管理员可创建，且不可设为默认）',
    enum: ['user', 'shared'],
    default: 'user',
  })
  @IsOptional()
  @IsIn(['user', 'shared'])
  scope?: string;
}
