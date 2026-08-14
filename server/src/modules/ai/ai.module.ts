import { Module } from '@nestjs/common';
import { UserModule } from '../user/user.module';
import { AiClientService } from './ai-client.service';
import { AiChatConfigController } from './ai-chat-config.controller';
import { AiChatSessionController } from './ai-chat-session.controller';
import { AiChatController } from './ai-chat.controller';
import { AiMemoryController } from './ai-memory.controller';
import { AiModelConfigController } from './ai-model-config.controller';
import { AiWebSearchConfigController } from './ai-web-search-config.controller';
import { AiOperLogController } from './ai-oper-log.controller';
import { AiFileLogController } from './ai-file-log.controller';
import { AiKbController } from './ai.controller';
import { AiStatsController } from './ai-stats.controller';

/**
 * AI 知识库模块
 * @description 提供 Node 网关 → Python AI 服务的代理能力。
 * 后续新增 AI 对话、分片管理等控制器时在此注册。
 */
@Module({
  imports: [UserModule],
  controllers: [
    AiKbController,
    AiModelConfigController,
    AiChatConfigController,
    AiChatController,
    AiChatSessionController,
    AiMemoryController,
    AiWebSearchConfigController,
    AiOperLogController,
    AiFileLogController,
    AiStatsController,
  ],
  providers: [AiClientService],
  exports: [AiClientService],
})
export class AiModule {}
