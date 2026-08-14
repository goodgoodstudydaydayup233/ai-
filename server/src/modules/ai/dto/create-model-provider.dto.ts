import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { IsArray, IsIn, IsInt, IsOptional, IsString, MaxLength, Min } from 'class-validator';

/** 创建服务商请求体（服务商为全局字典，后台可配置） */
export class CreateModelProviderDto {
  @ApiProperty({ description: '服务商标识（唯一，如 deepseek、moonshot）', maxLength: 50 })
  @IsString()
  @MaxLength(50)
  provider: string;

  @ApiProperty({ description: '显示名称', maxLength: 100 })
  @IsString()
  @MaxLength(100)
  label: string;

  @ApiPropertyOptional({ description: '默认 OpenAI 兼容 Base URL', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  default_base_url?: string;

  @ApiPropertyOptional({ description: '推荐模型列表', type: [String] })
  @IsOptional()
  @IsArray()
  @IsString({ each: true })
  default_models?: string[];

  @ApiPropertyOptional({ description: '排序（越小越靠前）', default: 0 })
  @IsOptional()
  @IsInt()
  @Min(0)
  sort?: number;

  @ApiPropertyOptional({ description: '状态: 0-启用 1-停用', default: '0' })
  @IsOptional()
  @IsIn(['0', '1'])
  status?: string;

  @ApiPropertyOptional({ description: '备注', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  remark?: string;
}
