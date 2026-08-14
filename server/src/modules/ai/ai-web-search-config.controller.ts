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
import { CreateWebSearchConfigDto } from './dto/create-web-search-config.dto';
import { UpdateWebSearchConfigDto } from './dto/update-web-search-config.dto';

/**
 * AI 联网搜索配置控制器（网关代理）
 * @description 联网搜索配置（当前支持博查 Bocha / Tavily API Key 等），
 * 鉴权后透传调用 Python AI 服务。API Key 由 Python 侧 AES-GCM 加密存储，响应一律脱敏（掩码）。
 * AI 配置开启"联网搜索"后，对话前会实时检索网页补充时效性信息。
 *
 * 两级作用域（scope）：
 * - user   用户级："我的配置"，每位用户独立维护（未配置时按偏好回退共享级）
 * - shared 共享级：平台公共配置，仅超级管理员（username === app.admin）可维护，全员回退可用
 *
 * @路由前缀 /{dev-api|prod-api}/ai/web-search-configs
 *
 * @接口
 * - GET    /ai/web-search-configs/current           全部联网搜索配置（用户级 + 共享级）
 * - PUT    /ai/web-search-configs/current           保存本人指定服务商配置（upsert）
 * - DELETE /ai/web-search-configs/current/:provider 清除本人指定服务商配置
 * - GET    /ai/web-search-configs/pref              读取"共享回退"偏好（默认启用）
 * - PUT    /ai/web-search-configs/pref              设置"共享回退"偏好
 * - PUT    /ai/web-search-configs/shared/:provider  保存共享级配置（仅超级管理员）
 * - DELETE /ai/web-search-configs/shared/:provider  清除共享级配置（仅超级管理员）
 * - GET    /ai/web-search-configs                   用户级配置分页列表
 * - GET    /ai/web-search-configs/:id               用户级配置详情
 * - POST   /ai/web-search-configs                   创建用户级配置
 * - PUT    /ai/web-search-configs/:id               更新用户级配置
 * - DELETE /ai/web-search-configs/:id               软删用户级配置
 *
 * @权限标识
 * - ai:web-search:list    列表
 * - ai:web-search:query   详情
 * - ai:web-search:add     新增
 * - ai:web-search:edit    更新
 * - ai:web-search:remove  删除
 */
@ApiTags('AI 联网搜索配置')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/web-search-configs')
export class AiWebSearchConfigController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），管理员透传 X-Admin 开放共享配置维护 */
  private isSuperAdmin(username: string): boolean {
    return username === this.configService.app.admin;
  }

  @Get()
  @ApiOperation({ summary: '联网搜索配置列表（分页）' })
  @Permission('ai:web-search:list')
  list(
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Query('keyword') keyword = '',
    @Req() req: Request,
  ) {
    return this.aiClient.listWebSearchConfigs(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(page),
      Number(pageSize),
      keyword,
    );
  }

  @Get('current')
  @ApiOperation({ summary: '全部联网搜索配置（每服务商至多一条）' })
  @Permission('ai:web-search:query')
  current(@Req() req: Request) {
    return this.aiClient.getCurrentWebSearchConfig(String(req.userInfo!.id), req.userInfo!.username);
  }

  @Put('current')
  @ApiOperation({ summary: '保存指定服务商联网搜索配置（upsert：已有则更新，无则创建）' })
  @Permission('ai:web-search:edit')
  saveCurrent(@Body() dto: UpdateWebSearchConfigDto, @Req() req: Request) {
    return this.aiClient.saveWebSearchConfig(String(req.userInfo!.id), req.userInfo!.username, dto);
  }

  @Delete('current/:provider')
  @ApiOperation({ summary: '清除指定服务商联网搜索配置' })
  @Permission('ai:web-search:remove')
  clearCurrent(@Param('provider') provider: string, @Req() req: Request) {
    return this.aiClient.deleteCurrentWebSearchConfig(String(req.userInfo!.id), req.userInfo!.username, provider);
  }

  @Get('pref')
  @ApiOperation({ summary: '读取"共享回退"偏好（默认启用）' })
  @Permission('ai:web-search:query')
  pref(@Req() req: Request) {
    return this.aiClient.getWebSearchPref(String(req.userInfo!.id), req.userInfo!.username);
  }

  @Put('pref')
  @ApiOperation({ summary: '设置"共享回退"偏好（true-启用回退 / false-仅用用户级配置）' })
  @Permission('ai:web-search:edit')
  setPref(@Body() dto: { use_shared?: boolean }, @Req() req: Request) {
    return this.aiClient.setWebSearchPref(
      String(req.userInfo!.id),
      req.userInfo!.username,
      dto.use_shared ?? true,
    );
  }

  @Put('shared/:provider')
  @ApiOperation({ summary: '保存共享级配置（平台公共能力，仅超级管理员）' })
  @Permission('ai:web-search:edit')
  saveShared(@Param('provider') provider: string, @Body() dto: UpdateWebSearchConfigDto, @Req() req: Request) {
    return this.aiClient.saveSharedWebSearchConfig(
      String(req.userInfo!.id),
      req.userInfo!.username,
      provider,
      {
        api_key: dto.api_key,
        base_url: dto.base_url,
        count: dto.count,
        freshness: dto.freshness,
        status: dto.status,
        remark: dto.remark,
      },
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Delete('shared/:provider')
  @ApiOperation({ summary: '清除共享级配置（仅超级管理员）' })
  @Permission('ai:web-search:remove')
  clearShared(@Param('provider') provider: string, @Req() req: Request) {
    return this.aiClient.deleteSharedWebSearchConfig(
      String(req.userInfo!.id),
      req.userInfo!.username,
      provider,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Get(':id')
  @ApiOperation({ summary: '联网搜索配置详情' })
  @Permission('ai:web-search:query')
  detail(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.getWebSearchConfig(String(req.userInfo!.id), req.userInfo!.username, id);
  }

  @Post()
  @ApiOperation({ summary: '创建联网搜索配置' })
  @Permission('ai:web-search:add')
  create(@Body() dto: CreateWebSearchConfigDto, @Req() req: Request) {
    return this.aiClient.createWebSearchConfig(String(req.userInfo!.id), req.userInfo!.username, dto);
  }

  @Put(':id')
  @ApiOperation({ summary: '更新联网搜索配置' })
  @Permission('ai:web-search:edit')
  update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateWebSearchConfigDto, @Req() req: Request) {
    return this.aiClient.updateWebSearchConfig(String(req.userInfo!.id), req.userInfo!.username, id, dto);
  }

  @Delete(':id')
  @ApiOperation({ summary: '删除联网搜索配置' })
  @Permission('ai:web-search:remove')
  remove(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.deleteWebSearchConfig(String(req.userInfo!.id), req.userInfo!.username, id);
  }
}
