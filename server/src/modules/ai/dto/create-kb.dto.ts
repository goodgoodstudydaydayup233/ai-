import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { IsIn, IsOptional, IsString, MaxLength } from 'class-validator';

/** 创建知识库请求体 */
export class CreateKbDto {
  @ApiProperty({ description: '知识库名称', maxLength: 100 })
  @IsString()
  @MaxLength(100)
  name: string;

  @ApiPropertyOptional({ description: '知识库描述', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  description?: string;

  @ApiPropertyOptional({
    description: '向量库后端：milvus / chroma；不传则由 AI 服务按全局配置自动解析（auto）',
    enum: ['milvus', 'chroma'],
  })
  @IsOptional()
  @IsIn(['milvus', 'chroma'])
  vector_backend?: string;

  @ApiPropertyOptional({
    description: '作用域：user-用户级（默认）/ shared-共享级（平台公共，仅超级管理员可创建）',
    enum: ['user', 'shared'],
    default: 'user',
  })
  @IsOptional()
  @IsIn(['user', 'shared'])
  scope?: string;
}
