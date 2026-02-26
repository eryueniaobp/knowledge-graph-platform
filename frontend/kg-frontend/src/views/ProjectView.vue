<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  getProject,
  updateProject,
  uploadFile,
  getGraph,
  getUploads,
  getStats,
  clearGraph,
} from '../api'
import { ElMessage, ElMessageBox } from 'element-plus'
import KnowledgeGraph from '../components/KnowledgeGraph.vue'

const route = useRoute()
const router = useRouter()
const projectId = computed(() => route.params.id as string)

const project = ref<any>({})
const graphData = ref<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] })
const uploads = ref<any[]>([])
const stats = ref<any>({})
const uploading = ref(false)
const loadingGraph = ref(false)
const selectedNode = ref<any>(null)
const activeTab = ref('graph')
const schemaDefEdit = ref('')
const showSchemaDialog = ref(false)

// Upload form
const uploadSchemaDef = ref('')

async function loadAll() {
  loadingGraph.value = true
  try {
    const [pRes, gRes, uRes, sRes] = await Promise.all([
      getProject(projectId.value),
      getGraph(projectId.value),
      getUploads(projectId.value),
      getStats(projectId.value),
    ])
    project.value = pRes.data
    graphData.value = gRes.data
    uploads.value = uRes.data
    stats.value = sRes.data
    schemaDefEdit.value = project.value.schema_def || ''
  } catch (e) {
    ElMessage.error('加载项目数据失败')
  } finally {
    loadingGraph.value = false
  }
}

async function handleUpload(options: any) {
  uploading.value = true
  const formData = new FormData()
  formData.append('file', options.file)
  if (uploadSchemaDef.value.trim()) {
    formData.append('schema_def', uploadSchemaDef.value)
  }
  try {
    const res = await uploadFile(projectId.value, formData)
    ElMessage.success(
      `解析完成：提取了 ${res.data.node_count} 个实体，${res.data.edge_count} 条关系`
    )
    loadAll()
  } catch (e: any) {
    ElMessage.error('文件解析失败：' + (e.response?.data?.error || e.message))
  } finally {
    uploading.value = false
  }
}

async function handleClearGraph() {
  try {
    await ElMessageBox.confirm('确定要清空所有图谱数据吗？此操作不可恢复。', '确认清空', {
      type: 'warning',
    })
    await clearGraph(projectId.value)
    ElMessage.success('图谱数据已清空')
    loadAll()
  } catch (e) {
    // cancelled
  }
}

async function handleSaveSchema() {
  try {
    await updateProject(projectId.value, {
      name: project.value.name,
      description: project.value.description,
      schema_def: schemaDefEdit.value,
    })
    ElMessage.success('图谱定义已保存')
    showSchemaDialog.value = false
    project.value.schema_def = schemaDefEdit.value
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

function handleNodeClick(node: any) {
  selectedNode.value = node
}

function goHome() {
  router.push({ name: 'home' })
}

onMounted(loadAll)
</script>

<template>
  <div class="project-page">
    <!-- Top Bar -->
    <div class="top-bar">
      <div class="top-bar-inner">
        <div class="top-left">
          <el-button text @click="goHome">
            <el-icon><ArrowLeft /></el-icon>
            返回
          </el-button>
          <el-divider direction="vertical" />
          <el-icon :size="20" color="#409eff"><Share /></el-icon>
          <h2>{{ project.name || '加载中...' }}</h2>
        </div>
        <div class="top-right">
          <el-tag v-if="stats.node_count" type="primary" effect="plain">
            {{ stats.node_count }} 个实体
          </el-tag>
          <el-tag v-if="stats.edge_count" type="success" effect="plain">
            {{ stats.edge_count }} 条关系
          </el-tag>
        </div>
      </div>
    </div>

    <!-- Main Content -->
    <div class="main-content">
      <!-- Left Panel -->
      <div class="left-panel">
        <el-tabs v-model="activeTab" class="panel-tabs">
          <!-- Upload Tab -->
          <el-tab-pane label="上传文件" name="upload">
            <div class="panel-section">
              <el-upload
                :http-request="handleUpload"
                :show-file-list="false"
                :disabled="uploading"
                accept=".txt,.csv,.json,.docx,.pdf,.xlsx,.xls,.md"
                drag
              >
                <div class="upload-area">
                  <el-icon v-if="!uploading" :size="40" color="#409eff"><UploadFilled /></el-icon>
                  <el-icon v-else :size="40" class="is-loading" color="#409eff"><Loading /></el-icon>
                  <p v-if="!uploading">拖拽文件到此处，或点击上传</p>
                  <p v-else>AI 正在分析文件内容...</p>
                  <p class="upload-hint">
                    支持 TXT、CSV、JSON、DOCX、PDF、XLSX、MD
                  </p>
                </div>
              </el-upload>

              <el-input
                v-model="uploadSchemaDef"
                type="textarea"
                :rows="3"
                placeholder="图谱定义说明（可选）：定义需要提取的实体和关系类型"
                style="margin-top: 12px"
              />
            </div>
          </el-tab-pane>

          <!-- Stats Tab -->
          <el-tab-pane label="统计信息" name="stats">
            <div class="panel-section">
              <div class="stat-grid">
                <div class="stat-item">
                  <div class="stat-number">{{ stats.node_count || 0 }}</div>
                  <div class="stat-label">实体数量</div>
                </div>
                <div class="stat-item">
                  <div class="stat-number">{{ stats.edge_count || 0 }}</div>
                  <div class="stat-label">关系数量</div>
                </div>
              </div>

              <div v-if="stats.label_distribution" class="dist-section">
                <h4>实体类型分布</h4>
                <div
                  v-for="(count, label) in stats.label_distribution"
                  :key="label as string"
                  class="dist-item"
                >
                  <span class="dist-label">{{ label }}</span>
                  <el-progress
                    :percentage="Math.round((count as number / stats.node_count) * 100)"
                    :stroke-width="12"
                  />
                </div>
              </div>

              <div v-if="stats.relation_distribution" class="dist-section">
                <h4>关系类型分布</h4>
                <div
                  v-for="(count, rel) in stats.relation_distribution"
                  :key="rel as string"
                  class="dist-item"
                >
                  <span class="dist-label">{{ rel }}</span>
                  <el-tag size="small">{{ count }}</el-tag>
                </div>
              </div>
            </div>
          </el-tab-pane>

          <!-- History Tab -->
          <el-tab-pane label="上传历史" name="history">
            <div class="panel-section">
              <div v-for="u in uploads" :key="u.id" class="history-item">
                <div class="history-name">
                  <el-icon><Document /></el-icon>
                  {{ u.filename }}
                </div>
                <div class="history-meta">
                  <el-tag :type="u.status === 'done' ? 'success' : u.status === 'error' ? 'danger' : 'warning'" size="small">
                    {{ u.status === 'done' ? '完成' : u.status === 'error' ? '失败' : '处理中' }}
                  </el-tag>
                  <span>{{ u.node_count }}节点 / {{ u.edge_count }}关系</span>
                </div>
              </div>
              <div v-if="uploads.length === 0" class="empty-hint">
                暂无上传记录
              </div>
            </div>
          </el-tab-pane>

          <!-- Settings Tab -->
          <el-tab-pane label="设置" name="settings">
            <div class="panel-section">
              <el-button type="primary" @click="showSchemaDialog = true" style="width: 100%; margin-bottom: 12px">
                <el-icon><Edit /></el-icon>
                编辑图谱定义
              </el-button>
              <el-button type="danger" plain @click="handleClearGraph" style="width: 100%">
                <el-icon><Delete /></el-icon>
                清空图谱数据
              </el-button>
            </div>
          </el-tab-pane>
        </el-tabs>
      </div>

      <!-- Right: Graph -->
      <div class="right-panel" v-loading="loadingGraph">
        <KnowledgeGraph
          :nodes="graphData.nodes"
          :edges="graphData.edges"
          @node-click="handleNodeClick"
        />
      </div>
    </div>

    <!-- Node Detail Drawer -->
    <el-drawer v-model="selectedNode" title="节点详情" :size="360" direction="rtl">
      <template v-if="selectedNode">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="名称">{{ selectedNode.name }}</el-descriptions-item>
          <el-descriptions-item label="类型">{{ selectedNode.value }}</el-descriptions-item>
          <template v-if="selectedNode.properties">
            <el-descriptions-item
              v-for="(v, k) in selectedNode.properties"
              :key="k as string"
              :label="k as string"
            >
              {{ v }}
            </el-descriptions-item>
          </template>
        </el-descriptions>
      </template>
    </el-drawer>

    <!-- Schema Edit Dialog -->
    <el-dialog v-model="showSchemaDialog" title="编辑图谱定义说明" width="560px">
      <el-input
        v-model="schemaDefEdit"
        type="textarea"
        :rows="8"
        placeholder="定义需要提取的实体类型和关系类型，例如：&#10;实体类型：人物、组织、地点&#10;关系类型：属于、位于、合作"
      />
      <template #footer>
        <el-button @click="showSchemaDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSaveSchema">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.project-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.top-bar {
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  padding: 12px 20px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
  position: sticky;
  top: 0;
  z-index: 100;
}

.top-bar-inner {
  max-width: 1600px;
  margin: 0 auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.top-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.top-left h2 {
  font-size: 18px;
  font-weight: 600;
  margin: 0;
}

.top-right {
  display: flex;
  gap: 8px;
}

.main-content {
  display: flex;
  flex: 1;
  max-width: 1600px;
  margin: 0 auto;
  width: 100%;
  padding: 16px;
  gap: 16px;
}

.left-panel {
  width: 360px;
  flex-shrink: 0;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  overflow: hidden;
}

.panel-tabs {
  height: 100%;
}

:deep(.el-tabs__header) {
  margin: 0;
  padding: 0 16px;
}

:deep(.el-tabs__content) {
  padding: 0;
}

.panel-section {
  padding: 16px;
}

.right-panel {
  flex: 1;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  min-height: 600px;
  overflow: hidden;
}

.upload-area {
  padding: 24px;
  text-align: center;
}

.upload-area p {
  margin-top: 8px;
  color: #606266;
}

.upload-hint {
  font-size: 12px;
  color: #909399 !important;
}

.stat-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 20px;
}

.stat-item {
  background: #f5f7fa;
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}

.stat-number {
  font-size: 28px;
  font-weight: 700;
  color: #409eff;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

.dist-section {
  margin-top: 16px;
}

.dist-section h4 {
  font-size: 14px;
  margin-bottom: 8px;
  color: #303133;
}

.dist-item {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.dist-label {
  min-width: 60px;
  font-size: 13px;
  color: #606266;
}

.history-item {
  padding: 10px 0;
  border-bottom: 1px solid #f0f0f0;
}

.history-name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  margin-bottom: 4px;
}

.history-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #909399;
}

.empty-hint {
  text-align: center;
  color: #c0c4cc;
  padding: 24px;
}
</style>
