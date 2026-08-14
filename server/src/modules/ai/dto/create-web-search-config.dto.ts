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

/** 创建联网搜索配置请求体（服务商：博查 Bocha / Tavily） */
export class CreateWebSearchConfigDto {
  @ApiPropertyOptional({ description: '服务商标识: bocha-博查 / tavily-Tavily', default: 'bocha' })
  @IsOptional()
  @IsIn(['bocha', 'tavily'])
  provider?: string;

  @ApiProperty({ description: '搜索 API Key（明文传输，服务端加密存储）', maxLength: 500 })
  @IsString()
  @MaxLength(500)
  api_key: string;

  @ApiPropertyOptional({ description: '搜索 API 端点（空则用默认）', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  base_url?: string;

  @ApiPropertyOptional({ description: '每次搜索返回条数（1-10）', default: 5 })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(10)
  count?: number;

  @ApiPropertyOptional({ description: '时间过滤: 博查 noLimit/oneDay/...；Tavily day/week/month/year', default: 'noLimit' })
  @IsOptional()
  @IsIn(['noLimit', 'oneDay', 'oneWeek', 'oneMonth', 'oneYear', 'day', 'week', 'month', 'year'])
  freshness?: string;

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
