import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import {
  IsArray,
  IsInt,
  IsNumber,
  IsOptional,
  IsString,
  Max,
  MaxLength,
  Min,
  registerDecorator,
  ValidationOptions,
  ValidatorConstraint,
  ValidatorConstraintInterface,
} from 'class-validator';

/** 多模态消息内容块（OpenAI 兼容格式，透传给 Python 侧，与 ai-server schemas/chat.py 对齐） */
export type ChatContentPart =
  | { type: 'text'; text: string }
  | { type: 'image_url'; image_url: { url: string } };

/** 消息内容校验：允许纯文本，或 OpenAI 多模态 content 块数组（含图片，适配多模态模型） */
@ValidatorConstraint({ name: 'isChatContent', async: false })
export class IsChatContentConstraint implements ValidatorConstraintInterface {
  validate(value: unknown): boolean {
    if (typeof value === 'string') return value.length <= 20000;
    if (!Array.isArray(value)) return false;
    return value.every((part) => {
      if (!part || typeof part !== 'object') return false;
      const p = part as Record<string, unknown>;
      if (p.type === 'text') return typeof p.text === 'string';
      if (p.type === 'image_url') {
        const img = (p.image_url ?? {}) as Record<string, unknown>;
        return typeof img.url === 'string' && img.url.length > 0;
      }
      return false;
    });
  }

  defaultMessage(): string {
    return 'content 必须为纯文本或多模态内容块数组（OpenAI 格式）';
  }
}

export function IsChatContent(validationOptions?: ValidationOptions) {
  return function (object: object, propertyName: string) {
    registerDecorator({
      target: object.constructor,
      propertyName,
      options: validationOptions,
      constraints: [],
      validator: IsChatContentConstraint,
    });
  };
}

/** 对话消息（仅 user / assistant） */
export class StreamChatMessageDto {
  @ApiProperty({ description: '角色', enum: ['user', 'assistant'] })
  @IsString()
  role: 'user' | 'assistant';

  @ApiProperty({ description: '消息内容：纯文本或多模态内容块数组（OpenAI 格式，图片随图片输入功能上传）' })
  @IsChatContent()
  content: string | ChatContentPart[];
}

/** 流式对话请求体（预览对话，参数取自 AI 配置表单实时值） */
export class StreamChatDto {
  @ApiProperty({ description: '用户启用的模型配置 ID' })
  @IsInt()
  model_config_id: number;

  @ApiPropertyOptional({ description: '人设/系统提示词', maxLength: 20000, default: '' })
  @IsOptional()
  @IsString()
  @MaxLength(20000)
  system_prompt?: string;

  @ApiPropertyOptional({ description: '关联知识库 ID 列表（RAG 检索）', type: [Number], default: [] })
  @IsOptional()
  @IsArray()
  @IsInt({ each: true })
  kb_ids?: number[];

  @ApiPropertyOptional({ description: '生成温度（0-2）', default: 0.7 })
  @IsOptional()
  @IsNumber()
  @Min(0)
  @Max(2)
  temperature?: number;

  @ApiPropertyOptional({ description: '最大输出 token 数', default: 2048 })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(8192)
  max_tokens?: number;

  @ApiPropertyOptional({ description: '关联 AI 配置 ID（启用长期记忆时生效）' })
  @IsOptional()
  @IsInt()
  chat_config_id?: number;

  @ApiPropertyOptional({ description: '关联会话 ID（会话模式落库消息；预览对话可不传）' })
  @IsOptional()
  @IsInt()
  session_id?: number;

  @ApiProperty({ description: '对话历史（最近记忆轮数内，最后一条必须为 user）', type: [StreamChatMessageDto] })
  @IsArray()
  messages: StreamChatMessageDto[];
}
