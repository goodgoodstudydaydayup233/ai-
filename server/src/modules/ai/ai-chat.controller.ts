import { Body, Controller, HttpException, Post, Req, Res, UseGuards } from '@nestjs/common';
import { ApiBearerAuth, ApiOperation, ApiTags } from '@nestjs/swagger';
import type { Request, Response } from 'express';
import { JwtAuthGuard } from '../../common/guards/jwt-auth.guard';
import { Permission } from '../../common/decorators/permission.decorator';
import { AiClientService } from './ai-client.service';
import { StreamChatDto } from './dto/stream-chat.dto';

/**
 * AI 对话控制器（网关代理，SSE 流式透传）
 * @description AI 配置页"边配边聊"预览对话：Node 鉴权后透传 Python 的 SSE 流，
 * 支持客户端中断（请求关闭时中止上游流）。
 *
 * @路由前缀 /{dev-api|prod-api}/ai/chat
 *
 * @接口
 * - POST /ai/chat/stream   流式对话（text/event-stream）
 *
 * @权限标识
 * - ai:chat:chat   对话
 */
@ApiTags('AI 对话')
@ApiBearerAuth()
@UseGuards(JwtAuthGuard)
@Controller('ai/chat')
export class AiChatController {
  constructor(private readonly aiClient: AiClientService) {}

  @Post('stream')
  @ApiOperation({ summary: '流式对话（SSE）' })
  @Permission('ai:chat:chat')
  async stream(@Body() dto: StreamChatDto, @Req() req: Request, @Res() res: Response) {
    const upstream = await this.aiClient.streamChat(
      String(req.userInfo!.id),
      req.userInfo!.username,
      dto,
    );

    // 非 2xx：Python 返回 JSON 错误（如模型配置缺失），读取并透传
    if (!upstream.ok) {
      let message = `AI 服务调用失败(${upstream.status})`;
      try {
        const data = (await upstream.json()) as { message?: string; detail?: string };
        message = data?.message ?? data?.detail ?? message;
      } catch {
        /* 保留默认信息 */
      }
      throw new HttpException(message, upstream.status);
    }

    // SSE 响应头（禁用缓冲，保证实时性）
    res.setHeader('Content-Type', 'text/event-stream; charset=utf-8');
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('Connection', 'keep-alive');
    res.setHeader('X-Accel-Buffering', 'no');
    res.flushHeaders?.();

    const reader = upstream.body?.getReader();
    if (!reader) {
      res.status(502).json({ code: 502, message: 'AI 服务返回异常' });
      return;
    }

    // 客户端断开（刷新/取消/中断）时中止上游流，避免资源泄漏
    req.on('close', () => {
      void upstream.body?.cancel?.().catch(() => undefined);
    });

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        res.write(Buffer.from(value));
      }
      res.end();
    } catch {
      // 客户端已断开或上游中断，静默结束
      if (!res.writableEnded) res.end();
    }
  }
}
