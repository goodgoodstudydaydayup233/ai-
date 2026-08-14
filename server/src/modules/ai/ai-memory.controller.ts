import {
  Body,
  Controller,
  Delete,
  Get,
  Param,
  ParseIntPipe,
  Post,
  Put,
  Query,
  Req,
  UseGuards,
} from '@nestjs/common';
import { ApiBearerAuth, ApiOperation, ApiTags } from '@nestjs/swagger';
import type { Request } from 'express';
import { AppConfigService } from '../../core/config/config.service';
import { JwtAuthGuard } from '../../common/guards/jwt-auth.guard';
import { Permission } from '../../common/decorators/permission.decorator';
import { AiClientService } from './ai-client.service';
import { CreateMemoryDto, UpdateMemoryDto } from './dto/memory.dto';

/**
 * 长期记忆控制器（网关代理）
 * @description 对话中自动抽取 + 手动维护的用户长期记忆条目管理。
 * 普通用户仅本人记忆；超级管理员（与 PermissionGuard 的 isSuperAdmin 同一判定，
 * 即 username === app.admin）可查看全部用户 / 按用户过滤，并附带归属用户与 AI 配置
 * 信息，供「长期记忆」管理页区分"哪个用户 / 哪个 AI 配置"。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/memories
 *
 * @接口
 * - GET    /ai/memories               记忆分页列表（支持按 AI 配置 / 关键字 / 用户过滤）
 * - GET    /ai/memories/:id           记忆详情
 * - POST   /ai/memories               新增记忆（手动记录）
 * - POST   /ai/memories/cleanup       清理过期记忆（手动触发，与每小时定时任务共用逻辑）
 * - PUT    /ai/memories/:id           更新记忆
 * - DELETE /ai/memories/:id           删除记忆
 *
 * @权限标识
 * - ai:memory:list      列表
 * - ai:memory:query     详情
 * - ai:memory:add       新增
 * - ai:memory:edit      更新
 * - ai:memory:remove    删除
 * - ai:memory:cleanup   清理过期记忆
 */
@ApiTags('长期记忆')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/memories')
export class AiMemoryController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），管理员透传 X-Admin 开放全量数据 */
  private isSuperAdmin(username: string): boolean {
    return username === this.configService.app.admin;
  }

  @Get()
  @ApiOperation({ summary: '记忆列表（分页）' })
  @Permission('ai:memory:list')
  list(
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Query('chatConfigId') chatConfigId = '0',
    @Query('keyword') keyword = '',
    @Query('userId') userId = '',
    @Req() req: Request,
  ) {
    return this.aiClient.listMemories(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(page),
      Number(pageSize),
      Number(chatConfigId),
      keyword,
      this.isSuperAdmin(req.userInfo!.username),
      String(userId ?? ''),
    );
  }

  @Get(':id')
  @ApiOperation({ summary: '记忆详情' })
  @Permission('ai:memory:query')
  detail(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.getMemory(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Post('cleanup')
  @ApiOperation({ summary: '清理过期记忆' })
  @Permission('ai:memory:cleanup')
  cleanup(@Req() req: Request) {
    return this.aiClient.cleanupMemories(String(req.userInfo!.id), req.userInfo!.username);
  }

  @Post()
  @ApiOperation({ summary: '新增记忆' })
  @Permission('ai:memory:add')
  create(@Body() dto: CreateMemoryDto, @Req() req: Request) {
    return this.aiClient.createMemory(String(req.userInfo!.id), req.userInfo!.username, dto);
  }

  @Put(':id')
  @ApiOperation({ summary: '更新记忆' })
  @Permission('ai:memory:edit')
  update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateMemoryDto, @Req() req: Request) {
    return this.aiClient.updateMemory(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      dto,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Delete(':id')
  @ApiOperation({ summary: '删除记忆' })
  @Permission('ai:memory:remove')
  remove(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.deleteMemory(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }
}
