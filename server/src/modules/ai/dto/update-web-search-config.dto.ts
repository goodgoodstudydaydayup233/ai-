import { ApiPropertyOptional } from '@nestjs/swagger';
import { IsIn, IsInt, IsOptional, IsString, Max, MaxLength, Min } from 'class-validator';

/** 更新联网搜索配置请求体（api_key 留空表示不修改，字段可选） */
export class UpdateWebSearchConfigDto {
  @ApiPropertyOptional({ description: '服务商标识: bocha-博查 / tavily-Tavily' })
  @IsOptional()
  @IsIn(['bocha', 'tavily'])
  provider?: string;

  @ApiPropertyOptional({ description: '搜索 API Key，留空不修改', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  api_key?: string;

  @ApiPropertyOptional({ description: '搜索 API 端点（传空串清除为默认），博查/Tavily 各自默认端点不同', maxLength: 500 })
  @IsOptional()
  @IsString()
  @MaxLength(500)
  base_url?: string;

  @ApiPropertyOptional({ description: '每次搜索返回条数（1-10）' })
  @IsOptional()
  @IsInt()
  @Min(1)
  @Max(10)
  count?: number;

  @ApiPropertyOptional({ description: '时间过滤: 博查 noLimit/oneDay/...；Tavily day/week/month/year' })
  @IsOptional()
  @IsIn(['noLimit', 'oneDay', 'oneWeek', 'oneMonth', 'oneYear', 'day', 'week', 'month', 'year'])
  freshness?: string;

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
