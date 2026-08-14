import { Controller, Get, Query, Req, UseGuards } from '@nestjs/common';
import { ApiBearerAuth, ApiOperation, ApiTags } from '@nestjs/swagger';
import type { Request } from 'express';
import { AppConfigService } from '../../core/config/config.service';
import { JwtAuthGuard } from '../../common/guards/jwt-auth.guard';
import { Permission } from '../../common/decorators/permission.decorator';
import { AiClientService } from './ai-client.service';

/**
 * AI 操作审计日志控制器（网关代理）
 * @description 由 Python 侧 OperLogMiddleware 自动采集写操作（新增/更新/删除）审计信息，
 * Node 网关仅提供只读分页查询（按用户隔离，仅能看本人操作记录）。
 * 审计记录不提供新增/更新/删除接口，保证可追溯性。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/oper-logs
 *
 * @接口
 * - GET /ai/oper-logs   操作审计日志分页列表（支持关键字/状态/操作类型过滤）
 *
 * @权限标识
 * - ai:oper-log:list    列表
 */
@ApiTags('AI 操作审计日志')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/oper-logs')
export class AiOperLogController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），管理员可查看全部用户操作日志 */
  private isSuperAdmin(username: string): boolean {
    return username === this.configService.app.admin;
  }

  @Get()
  @ApiOperation({ summary: '操作审计日志列表（分页，管理员可按用户筛选）' })
  @Permission('ai:oper-log:list')
  list(
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Query('keyword') keyword = '',
    @Query('status') status = '',
    @Query('action') action = '',
    @Query('userId') userId = '',
    @Req() req: Request,
  ) {
    return this.aiClient.listOperLogs(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(page),
      Number(pageSize),
      keyword,
      status,
      action,
      this.isSuperAdmin(req.userInfo!.username),
      String(userId ?? ''),
    );
  }
}
