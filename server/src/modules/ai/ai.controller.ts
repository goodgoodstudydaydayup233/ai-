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
  Res,
  UploadedFile,
  UseGuards,
  UseInterceptors,
} from '@nestjs/common';
import { FileInterceptor } from '@nestjs/platform-express';
import { ApiBearerAuth, ApiConsumes, ApiOperation, ApiTags } from '@nestjs/swagger';
import type { Request, Response } from 'express';
import { AppConfigService } from '../../core/config/config.service';
import { JwtAuthGuard } from '../../common/guards/jwt-auth.guard';
import { Permission } from '../../common/decorators/permission.decorator';
import { AiClientService } from './ai-client.service';
import { CreateKbDto } from './dto/create-kb.dto';
import { UpdateKbDto } from './dto/update-kb.dto';

/** 上传文件大小上限（对齐 upload.maxSize 配置，默认 100MB） */
const MAX_UPLOAD_SIZE = 100 * 1024 * 1024;

/**
 * AI 知识库控制器（网关代理）
 * @description 提供知识库与文档上传接口，鉴权后透传调用 Python AI 服务。
 * 前端只请求本网关，Python 服务不直接暴露。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/kb
 *
 * @接口
 * - POST   /ai/kb                   创建知识库（Python 同步创建存储目录；scope=shared 仅超级管理员）
 * - GET    /ai/kb                   知识库列表（分页；本人用户级 + 全员共享级）
 * - GET    /ai/kb/:id               知识库详情
 * - PUT    /ai/kb/:id               更新知识库（共享级仅超级管理员）
 * - POST   /ai/kb/:id/documents     上传文档（共享级仅超级管理员）
 * - GET    /ai/kb/:id/documents     文档列表（分页）
 * - DELETE /ai/kb/:id               删除知识库（共享级仅超级管理员）
 *
 * @权限标识
 * - ai:kb:list    查询列表/文档列表
 * - ai:kb:query   详情
 * - ai:kb:add     新增知识库
 * - ai:kb:edit    更新知识库
 * - ai:kb:upload  上传文档
 */
@ApiTags('AI 知识库')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/kb')
export class AiKbController {
  constructor(
    private readonly aiClient: AiClientService,
    private readonly configService: AppConfigService,
  ) {}

  /** 当前用户是否为超级管理员（与 PermissionGuard 判定一致），管理员透传 X-Admin 开放共享级知识库维护 */
  private isSuperAdmin(username: string): boolean {
    return username === this.configService.app.admin;
  }

  @Post()
  @ApiOperation({ summary: '创建知识库' })
  @Permission('ai:kb:add')
  create(@Body() dto: CreateKbDto, @Req() req: Request) {
    return this.aiClient.createKb(
      String(req.userInfo!.id),
      req.userInfo!.username,
      { name: dto.name, description: dto.description, vector_backend: dto.vector_backend, scope: dto.scope },
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Get()
  @ApiOperation({ summary: '知识库列表（分页，管理员可按用户筛选）' })
  @Permission('ai:kb:list')
  list(
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Query('userId') userId = '',
    @Req() req: Request,
  ) {
    return this.aiClient.listKbs(
      String(req.userInfo!.id),
      req.userInfo!.username,
      Number(page),
      Number(pageSize),
      this.isSuperAdmin(req.userInfo!.username),
      String(userId ?? ''),
    );
  }

  @Get('vector-backends')
  @ApiOperation({ summary: '向量库后端可用性（Milvus / Chroma）' })
  @Permission('ai:kb:add')
  vectorBackends(@Req() req: Request) {
    return this.aiClient.listVectorBackends(String(req.userInfo!.id), req.userInfo!.username);
  }

  @Get(':id')
  @ApiOperation({ summary: '知识库详情' })
  @Permission('ai:kb:query')
  detail(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.getKb(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Put(':id')
  @ApiOperation({ summary: '更新知识库' })
  @Permission('ai:kb:edit')
  update(@Param('id', ParseIntPipe) id: number, @Body() dto: UpdateKbDto, @Req() req: Request) {
    return this.aiClient.updateKb(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      dto,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Delete(':id')
  @ApiOperation({ summary: '删除知识库（级联清理向量/文件/记录/关联配置）' })
  @Permission('ai:kb:remove')
  remove(@Param('id', ParseIntPipe) id: number, @Req() req: Request) {
    return this.aiClient.deleteKb(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Post(':id/documents')
  @ApiOperation({ summary: '上传知识库文档' })
  @ApiConsumes('multipart/form-data')
  @UseInterceptors(
    FileInterceptor(
      'file',
      {
        limits: { fileSize: MAX_UPLOAD_SIZE },
        // busboy 默认按 latin1 解码 multipart 文件名，中文名会被解析成乱码（如 è¿3å¹´…）
        // 浏览器 FormData 文件名按 UTF-8 字节传输，指定 utf8 即可无损还原原始文件名
        defParamCharset: 'utf8',
        // @types/multer 的 Options 声明了 defParamCharset（NestJS 自带 MulterOptions 未包含），断言到 multer 原生类型
      } as import('multer').Options,
    ),
  )
  @Permission('ai:kb:upload')
  upload(
    @Param('id', ParseIntPipe) id: number,
    @UploadedFile() file: Express.Multer.File | undefined,
    @Req() req: Request,
  ) {
    if (!file) {
      return { code: 400, message: '请选择要上传的文件' };
    }
    return this.aiClient.uploadDocument(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      {
        originalname: file.originalname,
        mimetype: file.mimetype,
        buffer: file.buffer,
      },
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Get(':id/documents')
  @ApiOperation({ summary: '知识库文档列表（分页）' })
  @Permission('ai:kb:list')
  listDocuments(
    @Param('id', ParseIntPipe) id: number,
    @Query('page') page = '1',
    @Query('pageSize') pageSize = '10',
    @Req() req: Request,
  ) {
    return this.aiClient.listDocuments(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      Number(page),
      Number(pageSize),
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Post(':id/documents/search')
  @ApiOperation({ summary: '知识库文档向量检索' })
  @Permission('ai:kb:search')
  search(
    @Param('id', ParseIntPipe) id: number,
    @Body() body: { query: string; top_k?: number },
    @Req() req: Request,
  ) {
    return this.aiClient.searchDocuments(
      String(req.userInfo!.id),
      req.userInfo!.username,
      id,
      body,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Get('documents/:docId/download')
  @ApiOperation({ summary: '下载原始文档' })
  @Permission('ai:kb:search')
  async download(
    @Param('docId', ParseIntPipe) docId: number,
    @Req() req: Request,
    @Res() res: Response,
  ) {
    const upstream = await this.aiClient.downloadDocument(
      String(req.userInfo!.id),
      req.userInfo!.username,
      docId,
      this.isSuperAdmin(req.userInfo!.username),
    );
    // 透传 Python 侧响应头（Content-Type / Content-Disposition / Content-Length）
    const contentType = upstream.headers.get('content-type');
    const disposition = upstream.headers.get('content-disposition');
    const contentLength = upstream.headers.get('content-length');
    if (contentType) res.setHeader('Content-Type', contentType);
    if (disposition) res.setHeader('Content-Disposition', disposition);
    if (contentLength) res.setHeader('Content-Length', contentLength);
    // 流式转发文件内容
    const reader = upstream.body?.getReader();
    res.flushHeaders?.();
    if (!reader) {
      res.status(502).json({ code: 502, message: 'AI 服务返回异常' });
      return;
    }
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        res.write(Buffer.from(value));
      }
      res.end();
    } catch (err) {
      res.status(502).json({ code: 502, message: '下载文件流中断' });
    }
  }

  @Delete('documents/:docId')
  @ApiOperation({ summary: '删除文档（连带清理向量与物理文件）' })
  @Permission('ai:kb:edit')
  removeDocument(@Param('docId', ParseIntPipe) docId: number, @Req() req: Request) {
    return this.aiClient.deleteDocument(
      String(req.userInfo!.id),
      req.userInfo!.username,
      docId,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }

  @Put('documents/:docId/rename')
  @ApiOperation({ summary: '重命名文档' })
  @Permission('ai:kb:edit')
  renameDocument(
    @Param('docId', ParseIntPipe) docId: number,
    @Body() body: { file_name: string },
    @Req() req: Request,
  ) {
    return this.aiClient.renameDocument(
      String(req.userInfo!.id),
      req.userInfo!.username,
      docId,
      body,
      this.isSuperAdmin(req.userInfo!.username),
    );
  }
}
