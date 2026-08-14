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
import { AiClientService, AiModelConfigResult, AiPageResult } from './ai-client.service';
import { CreateModelConfigDto } from './dto/create-model-config.dto';
import { CreateModelProviderDto } from './dto/create-model-provider.dto';
import { UpdateModelConfigDto } from './dto/update-model-config.dto';
import { UpdateModelProviderDto } from './dto/update-model-provider.dto';

/**
 * AI 模型配置控制器（网关代理）
 * @description 用户自管 LLM 供应商配置（API Key / Base URL 等），鉴权后透传调用 Python AI 服务。
 * API Key 由 Python 侧 AES-GCM 加密存储，响应一律脱敏（掩码）。
 * 该配置为后续 AI 对话能力提供可选的模型来源。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/model-configs
 *
 * @接口
 * - GET    /ai/model-configs/providers   服务商选项（默认 Base URL / 推荐模型）
 * - GET    /ai/model-configs             模型配置分页列表（本人用户级 + 全员共享级）
 * - GET    /ai/model-configs/:id         模型配置详情
 * - POST   /ai/model-configs             创建模型配置（scope=shared 仅超级管理员，且不可设默认）
 * - PUT    /ai/model-configs/:id         更新模型配置（共享级仅超级管理员）
 * - DELETE /ai/model-configs/:id         软删模型配置（共享级仅超级管理员）
 *
 * @权限标识
 * - ai:model:list    列表 / 服务商选项
 * - ai:model:query   详情
 * - ai:model:add     新增
 * - ai:model:edit    更新
 * - ai:model:remove  删除
 */
@ApiTags('AI 模型配置')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/model-configs')
export class AiModelConfigController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
    private readonly userRepository: UserRepository,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），管理员透传 X-Admin 开放共享级模型配置维护 */
  private isSuperAdmin(username: string): boolean {
    return username === this.configService.app.admin;
  }

  /**
   * 按 user_id 批量补全所属用户名（列表展示用）
   * @description Python 侧仅返回归属用户 ID（共享级为创建者），此处经 sys_user 表映射为可读的 username。
   */
  private async enrichUsernames<T extends { user_id: string }>(
    rows: T[],
  ): Promise<Array<T & { username: string | null }>> {
    const ids = [...new Set(rows.map((r) => Number(r.user_id)))].filter((n) => Number.isFinite(n) && n > 0);
    const users = await this.userRepository.findByIds(ids);
    const nameMap = new Map(users.map((u) => [u.id, u.username]));
    return rows.map((r) => ({ ...r, username: nameMap.get(Number(r.user_id)) ?? null }));
  }

  @Get('providers')
  @ApiOperation({ summary: '服务商选项列表' })
  @Permission('ai:model:list')
  providers() {
    return this.aiClient.listProviders();
  }

  @Get('providers/managed')
  @ApiOperation({ summary: '服务商管理列表（含停用）' })
  @Permission('ai:model:provider')
  managedProviders() {
    return this.aiClient.listManagedProviders();
  }

  @Post('providers')
  @ApiOperation({ summary: '新增服务商' })
  @Permission('ai:model:provider')
  createProvider(@Body() dto: CreateModelProviderDto) {
    return this.aiClient.createProvider(dto);
  }

  @Put('providers/:providerId')
  @ApiOperation({ summary: '更新服务商' })
  @Permission('ai:model:provider')
  updateProvider(@Param('providerId', ParseIntPipe) providerId: number, @Body() dto: UpdateModelProviderDto) {
    return this.aiClient.updateProvider(providerId, dto);
  }

  @Delete('providers/:providerId')
  @ApiOperation({ summary: '删除服务商' })
  @Permission('ai:model:provider')
  removeProvider(@Param('providerId', ParseIntPipe) providerId: number) {
    return this.aiClient.deleteProvider(providerId);
  }

  @Get()
  @ApiOperation({ summary: '模型配置列表（分页，管理员可按用户筛选）' })
  @Permission('ai:model:list')
  async list(
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Query('keyword') keyword = '',
    @Query('provider') provider = '',
    @Query('userId') userId = '',
    @Query('usableOnly') usableOnly = '',
    @Req() req: Request,
  ): Promise<AiPageResult<AiModelConfigResult>> {
    const result = await this.aiClient.listModelConfigs(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(page),
      Number(pageSize),
      keyword,
      provider,
      this.isSuperAdmin(req.userInfo!.username),
      String(userId ?? ''),
      usableOnly === 'true',
    );
    return { ...result, list: await this.enrichUsernames(result.list) };
  }

  @Get(':id')
  @ApiOperation({ summary: '模型配置详情' })
  @Permission('ai:model:query')
  detail(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.getModelConfig(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Post()
  @ApiOperation({ summary: '创建模型配置' })
  @Permission('ai:model:add')
  create(@Body() dto: CreateModelConfigDto, @Req() req: Request) {
    return this.aiClient.createModelConfig(
      String(req.userInfo!.id),
      req.userInfo!.username,
      dto,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Put(':id')
  @ApiOperation({ summary: '更新模型配置' })
  @Permission('ai:model:edit')
  update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateModelConfigDto, @Req() req: Request) {
    return this.aiClient.updateModelConfig(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      dto,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Delete(':id')
  @ApiOperation({ summary: '删除模型配置' })
  @Permission('ai:model:remove')
  remove(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.deleteModelConfig(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }
}
