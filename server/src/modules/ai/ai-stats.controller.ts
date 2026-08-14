import { Controller, Get, Query, Req, UseGuards } from '@nestjs/common';
import { ApiBearerAuth, ApiOperation, ApiTags } from '@nestjs/swagger';
import type { Request } from 'express';
import { AppConfigService } from '../../core/config/config.service';
import { JwtAuthGuard } from '../../common/guards/jwt-auth.guard';
import { Permission } from '../../common/decorators/permission.decorator';
import { AiClientService } from './ai-client.service';

/**
 * AI 统计控制器（网关代理）
 * @description 统计 AI 领域数据（知识库/文档/模型配置/AI配置/记忆/联网搜索配置/操作日志数量，
 * 以及对话/联网搜索/知识库检索次数）。数据来源均为 ai-server 自身领域库，不含网关侧系统数据。
 *
 * 维度说明：
 *  - 普通用户：本人维度（scope=user）
 *  - 超级管理员：全局维度（scope=global）+ 按用户统计
 *
 * @路由前缀 /{dev-api|prod-api}/ai/stats
 *
 * @接口
 * - GET /ai/stats/summary   统计总览（快照 + 事件指标）
 * - GET /ai/stats/by-user   按用户统计列表（仅超管）
 * - GET /ai/stats/trend     事件型指标近 N 日趋势
 *
 * @权限标识
 * - ai:stats:list   统计总览/按用户/趋势
 */
@ApiTags('AI 统计')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/stats')
export class AiStatsController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），透传 X-Admin 开放全局维度与按用户统计 */
  private isSuperAdmin(username: string): boolean {
    return username === this.configService.app.admin;
  }

  @Get('summary')
  @ApiOperation({ summary: '统计总览（快照 + 事件指标）' })
  @Permission('ai:stats:list')
  summary(@Req() req: Request) {
    return this.aiClient.getStatsSummary(
      String(req.userInfo!.id),
      req.userInfo!.username,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Get('by-user')
  @ApiOperation({ summary: '按用户统计列表（仅超管）' })
  @Permission('ai:stats:list')
  byUser(@Req() req: Request) {
    return this.aiClient.getStatsByUser(
      String(req.userInfo!.id),
      req.userInfo!.username,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Get('trend')
  @ApiOperation({ summary: '事件型指标趋势（近 N 日）' })
  @Permission('ai:stats:list')
  trend(
    @Query('metric') metric = 'chat',
    @Query('days') days = '7',
    @Req() req: Request,
  ) {
    return this.aiClient.getStatsTrend(
      String(req.userInfo!.id),
      req.userInfo!.username,
      metric,
      Number(days),
      this.isSuperAdmin(req.userInfo!.username),
    );
  }
}
