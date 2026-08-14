import { ApiProperty } from '@nestjs/swagger';
import { IsString, MaxLength, MinLength } from 'class-validator';

/**
 * 重命名对话会话请求体
 * @description 会话仅支持重命名（增删改查中的"改"），标题必填。
 */
export class RenameChatSessionDto {
  @ApiProperty({ description: '新的会话标题', minLength: 1, maxLength: 200 })
  @IsString()
  @MinLength(1)
  @MaxLength(200)
  title: string;
}
