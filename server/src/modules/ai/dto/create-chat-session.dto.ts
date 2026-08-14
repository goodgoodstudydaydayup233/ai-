import { ApiPropertyOptional } from '@nestjs/swagger';
import { IsInt, IsOptional, IsString, MaxLength } from 'class-validator';

/**
 * 新建对话会话请求体
 * @description 字段均可选：未指定配置/模型则进入会话后由用户再选择；
 * 省略 title 时由 Python 侧默认"新对话"，首次对话后按首条用户消息自动生成标题。
 */
export class CreateChatSessionDto {
  @ApiPropertyOptional({ description: '关联 AI 配置 ID' })
  @IsOptional()
  @IsInt()
  chat_config_id?: number;

  @ApiPropertyOptional({ description: '对话使用的模型配置 ID' })
  @IsOptional()
  @IsInt()
  model_config_id?: number;

  @ApiPropertyOptional({ description: '会话标题（省略则默认新对话）', maxLength: 200 })
  @IsOptional()
  @IsString()
  @MaxLength(200)
  title?: string;
}
