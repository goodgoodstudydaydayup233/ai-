import { Controller, Get, Query, Req, UseGuards } from '@nestjs/common';
import { ApiBearerAuth, ApiOperation, ApiTags } from '@nestjs/swagger';
import type { Request } from 'express';
import { JwtAuthGuard } from '../../common/guards/jwt-auth.guard';
import { Permission } from '../../common/decorators/permission.decorator';
import { AiClientService } from './ai-client.service';

/**
 * AI 文件日志控制器（网关代理）
 * @description 只读查看 Python AI 服务运行日志（logs/app.log，tail 读取），
 * 支持关键词 / 日志级别过滤，便于运维排查问题。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/file-logs
 *
 * @接口
 * - GET /ai/file-logs   应用日志内容（tail 最近 N 行，支持过滤）
 *
 * @权限标识
 * - ai:file-log:list    查看文件日志
 */
@ApiTags('AI 文件日志')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/file-logs')
export class AiFileLogController {
  constructor(private readonly aiClient: AiClientService) {}

  @Get()
  @ApiOperation({ summary: '应用日志列表（tail 读取）' })
  @Permission('ai:file-log:list')
  list(
    @Query('lines') lines = '200',
    @Query('keyword') keyword = '',
    @Query('level') level = '',
    @Req() req: Request,
  ) {
    return this.aiClient.getFileLogs(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(lines),
      keyword,
      level,
    );
  }
}
