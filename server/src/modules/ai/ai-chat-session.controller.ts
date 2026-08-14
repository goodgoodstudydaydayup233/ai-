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
import { AiChatSessionResult, AiClientService, AiPageResult } from './ai-client.service';
import { CreateChatSessionDto } from './dto/create-chat-session.dto';
import { RenameChatSessionDto } from './dto/rename-chat-session.dto';

/**
 * AI 对话会话控制器（网关代理）
 * @description 会话记录能力（类似豆包/聊天工具的会话列表）：会话是对话的最小容器，
 * 用户可对会话执行增删改（仅重命名）查；超级管理员可见所有用户会话并可按用户筛选。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/chat-sessions
 *
 * @接口
 * - GET    /ai/chat-sessions        会话分页列表（默认仅本人；管理员可按 userId 筛选）
 * - GET    /ai/chat-sessions/:id    会话详情（含消息历史）
 * - POST   /ai/chat-sessions        新建会话
 * - PUT    /ai/chat-sessions/:id    重命名会话（仅本人）
 * - DELETE /ai/chat-sessions/:id    软删会话（仅本人）
 *
 * @权限标识
 * - ai:chat:list    列表
 * - ai:chat:query   详情
 * - ai:chat:add     新增
 * - ai:chat:edit    更新（重命名）
 * - ai:chat:remove  删除
 */
@ApiTags('AI 对话会话')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/chat-sessions')
export class AiChatSessionController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
    private readonly userRepository: UserRepository,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），管理员可见所有用户会话 */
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
  @ApiOperation({ summary: '会话列表（分页，默认仅本人；管理员可按用户筛选）' })
  @Permission('ai:chat:list')
  async list(
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Query('keyword') keyword = '',
    @Query('userId') userId = '',
    @Req() req: Request,
  ): Promise<AiPageResult<AiChatSessionResult>> {
    const result = await this.aiClient.listChatSessions(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(page),
      Number(pageSize),
      keyword,
      this.isSuperAdmin(req.userInfo!.username),
      String(userId ?? ''),
    );
    return { ...result, list: await this.enrichUsernames(result.list) };
  }

  @Get(':id')
  @ApiOperation({ summary: '会话详情（含消息历史）' })
  @Permission('ai:chat:query')
  detail(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.getChatSession(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Post()
  @ApiOperation({ summary: '新建会话' })
  @Permission('ai:chat:add')
  create(@Body() dto: CreateChatSessionDto, @Req() req: Request) {
    return this.aiClient.createChatSession(String(req.userInfo!.id), req.userInfo!.username, dto);
  }

  @Put(':id')
  @ApiOperation({ summary: '重命名会话（仅本人可操作）' })
  @Permission('ai:chat:edit')
  rename(@Param('id', ParseIntPipe) id: number, @Body() dto: RenameChatSessionDto, @Req() req: Request) {
    return this.aiClient.renameChatSession(String(req.userInfo!.id), req.userInfo!.username, id, dto.title);
  }

  @Delete(':id')
  @ApiOperation({ summary: '删除会话（仅本人可操作）' })
  @Permission('ai:chat:remove')
  remove(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.deleteChatSession(String(req.userInfo!.id), req.userInfo!.username, id);
  }
}
