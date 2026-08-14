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
import { UserRepository } from '../user/user.repository';
import { AiClientService, AiChatConfigResult, AiPageResult } from './ai-client.service';
import { CreateChatConfigDto } from './dto/create-chat-config.dto';
import { UpdateChatConfigDto } from './dto/update-chat-config.dto';

/**
 * AI 助手配置控制器（网关代理）
 * @description AI 助手/角色配置管理（人设、记忆上下文轮数、关联知识库、长期记忆等），
 * 按网关透传的用户身份隔离，为后续 AI 对话能力提供配置来源。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/chat-configs
 *
 * @接口
 * - GET    /ai/chat-configs/vector-backends   向量库后端可用性（长期记忆用）
 * - GET    /ai/chat-configs              AI 配置分页列表
 * - GET    /ai/chat-configs/:id          AI 配置详情
 * - POST   /ai/chat-configs              创建 AI 配置
 * - PUT    /ai/chat-configs/:id          更新 AI 配置
 * - DELETE /ai/chat-configs/:id          软删 AI 配置
 *
 * @权限标识
 * - ai:chat:list    列表
 * - ai:chat:query   详情
 * - ai:chat:add     新增
 * - ai:chat:edit    更新
 * - ai:chat:remove  删除
 */
@ApiTags('AI 配置')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/chat-configs')
export class AiChatConfigController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
    private readonly userRepository: UserRepository,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），管理员可查看全部用户 AI 配置 */
  private isSuperAdmin(username: string): boolean {
    return username === this.configService.app.admin;
  }

  /**
   * 按 user_id 批量补全所属用户名（列表展示用）
   * @description Python 侧仅返回归属用户 ID，此处经 sys_user 表映射为可读的 username。
   */
  private async enrichUsernames<T extends { user_id: string }>(
    rows: T[],
  ): Promise<Array<T & { username: string | null }>> {
    const ids = [...new Set(rows.map((r) => Number(r.user_id)))].filter((n) => Number.isFinite(n) && n > 0);
    const users = await this.userRepository.findByIds(ids);
    const nameMap = new Map(users.map((u) => [u.id, u.username]));
    return rows.map((r) => ({ ...r, username: nameMap.get(Number(r.user_id)) ?? null }));
  }

  @Get()
  @ApiOperation({ summary: 'AI 配置列表（分页，管理员可按用户筛选）' })
  @Permission('ai:chat:list')
  async list(
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Query('keyword') keyword = '',
    @Query('status') status = '',
    @Query('userId') userId = '',
    @Req() req: Request,
  ): Promise<AiPageResult<AiChatConfigResult>> {
    const result = await this.aiClient.listChatConfigs(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(page),
      Number(pageSize),
      keyword,
      status,
      this.isSuperAdmin(req.userInfo!.username),
      String(userId ?? ''),
    );
    return { ...result, list: await this.enrichUsernames(result.list) };
  }

  @Get('vector-backends')
  @ApiOperation({ summary: '向量库后端可用性（长期记忆用）' })
  @Permission('ai:chat:add')
  vectorBackends(@Req() req: Request) {
    return this.aiClient.listMemoryVectorBackends(String(req.userInfo!.id), req.userInfo!.username);
  }

  @Get(':id')
  @ApiOperation({ summary: 'AI 配置详情' })
  @Permission('ai:chat:query')
  detail(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.getChatConfig(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Post()
  @ApiOperation({ summary: '创建 AI 配置' })
  @Permission('ai:chat:add')
  create(@Body() dto: CreateChatConfigDto, @Req() req: Request) {
    return this.aiClient.createChatConfig(String(req.userInfo!.id), req.userInfo!.username, dto);
  }

  @Put(':id')
  @ApiOperation({ summary: '更新 AI 配置' })
  @Permission('ai:chat:edit')
  update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateChatConfigDto, @Req() req: Request) {
    return this.aiClient.updateChatConfig(String(req.userInfo!.id), req.userInfo!.username, id, dto);
  }

  @Delete(':id')
  @ApiOperation({ summary: '删除 AI 配置' })
  @Permission('ai:chat:remove')
  remove(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.deleteChatConfig(String(req.userInfo!.id), req.userInfo!.username, id);
  }
}
