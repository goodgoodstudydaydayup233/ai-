import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import {
  IsIn,
  IsInt,
  IsOptional,
  IsString,
  Max,
  MaxLength,
  Min,
} from 'class-validator';

/** 记忆类型枚举 */
export const MEMORY_CATEGORIES = ['user_profile', 'fact', 'preference', 'general'] as const;

/** 新增长期记忆请求体 */
export class CreateMemoryDto {
  @ApiProperty({ description: '归属 AI 配置 ID' })
  @IsInt()
  chat_config_id: number;

  @ApiProperty({ description: '记忆内容', maxLength: 2000 })
  @IsString()
  @MaxLength(2000)
  content: string;

  @ApiPropertyOptional({ description: '记忆类型', enum: MEMORY_CATEGORIES, default: 'general' })
  @IsOptional()
  @IsIn(MEMORY_CATEGORIES)
  category?: string;

  @ApiPropertyOptional({ description: '重要性（0-100）', default: 50 })
  @IsOptional()
  @IsInt()
  @Min(0)
  @Max(100)
  importance?: number;
}

/** 更新长期记忆请求体（字段可选） */
export class UpdateMemoryDto {
  @ApiPropertyOptional({ description: '记忆内容', maxLength: 2000 })
  @IsOptional()
  @IsString()
  @MaxLength(2000)
  content?: string;

  @ApiPropertyOptional({ description: '记忆类型', enum: MEMORY_CATEGORIES })
  @IsOptional()
  @IsIn(MEMORY_CATEGORIES)
  category?: string;

  @ApiPropertyOptional({ description: '重要性（0-100）' })
  @IsOptional()
  @IsInt()
  @Min(0)
  @Max(100)
  importance?: number;

  @ApiPropertyOptional({ description: '状态: 0-启用 1-停用' })
  @IsOptional()
  @IsIn(['0', '1'])
  status?: string;
}
