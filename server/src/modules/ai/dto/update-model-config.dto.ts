import { ApiPropertyOptional } from '@nestjs/swagger';
import { IsBoolean, IsIn, IsOptional, IsString, MaxLength } from 'class-validator';

/** 更新模型配置请求体（字段可选；api_key 留空表示不修改） */
export class UpdateModelConfigDto {
  @ApiPropertyOptional({ description: '配置别名', maxLength: 100 })
  @IsOptional()
  @IsString()
  @MaxLength(100)
  name?: string;

  @ApiPropertyOptional({ description: '服务商标识', maxLength: 50 })
  @IsOptional()
  @IsString()
  @MaxLength(50)
  provider?: string;

  @ApiPropertyOptional({ description: '模型名', maxLength: 100 })
  @IsOptional()
  @IsString()
  @MaxLength(100)
  model_name?: string;

  @ApiPropertyOptional({ description: 'API Key，留空表示不修改', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  api_key?: string;

  @ApiPropertyOptional({ description: 'OpenAI 兼容 Base URL，留空使用服务商默认', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  base_url?: string;

  @ApiPropertyOptional({ description: '是否设为默认模型' })
  @IsOptional()
  @IsBoolean()
  is_default?: boolean;

  @ApiPropertyOptional({ description: '是否支持图片输入（多模态）: 0-否 1-是' })
  @IsOptional()
  @IsIn(['0', '1'])
  support_image?: string;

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
