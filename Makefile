# 织境常用命令。标注 TODO 的目标由后续任务实现。
.PHONY: test lint up down seed e2e e2e-mock-data coverage-check ports components-check patches-check offline-package mock-data dev-metadata dev-metadata-remove \
	cloud-unit cloud-tools cloud-deploy cloud-info cloud-uninstall cloud-build cloud-images cloud-dev-metadata cloud-dev-metadata-remove \
	cloud-lint cloud-test cloud-e2e cloud-seed cloud-mock-data cloud-dev cloud-dev-reset \
	cloud-stop cloud-start cloud-status cloud-om-backup cloud-om-restore cloud-om-inventory cloud-om-post-upgrade cloud-om-fuseki-reset

# 开发机没有 uv 时（如 DOKS 上的 devbox）提示改用集群内运行（030 FR-001a）
define require_uv
	@command -v uv >/dev/null 2>&1 || { echo "未找到 uv：本机无法运行 $(1)，请改用 make cloud-$(1)（在集群内对当前工作区运行）"; exit 2; }
endef

test:
	$(call require_uv,test)
	uv run pytest --cov --cov-report=term-missing --cov-report=json:coverage.json

DIFF_BASE ?= HEAD
coverage-check:
	uv run python -m tools.coverage_gate --base $(DIFF_BASE) --python coverage.json --lcov apps/web/coverage/lcov.info --lcov packages/ui/coverage/lcov.info$(if $(wildcard coverage/bash/cobertura.xml), --cobertura coverage/bash/cobertura.xml)

lint:
	$(call require_uv,lint)
	uv run ruff check .
	uv run ruff format --check .
	uv run pyright
	pnpm lint

# 环境：local（默认）或 lite（降低资源），如 make up ENV=lite
ENV ?= local

up:
	tools/up.sh up $(ENV)

down:
	tools/up.sh down

seed:
	set -a; . ./.env.local; set +a; SSL_CERT_FILE=$$(mktemp) && docker exec paperclip-caddy-1 cat /data/caddy/pki/authorities/local/root.crt > $$SSL_CERT_FILE && SSL_CERT_FILE=$$SSL_CERT_FILE uv run python -m tools.seed

# 006 开发态元数据导入：把 003 表定义作为开发态测试元数据写入本地集群的 OM（可重复执行，幂等）
# 凭证取自 .env.local 的 provisioner 客户端；临时端口转发到 18585，不占用 make ports 的 8585
DEV_OM_PORT ?= 18585
define dev_metadata
	set -a; . ./.env.local; set +a; SSL_CERT_FILE=$$(mktemp) && docker exec paperclip-caddy-1 cat /data/caddy/pki/authorities/local/root.crt > $$SSL_CERT_FILE && export SSL_CERT_FILE; \
	kubectl --context kind-contexture -n contexture port-forward svc/openmetadata $(DEV_OM_PORT):8585 >/dev/null 2>&1 & PF=$$!; trap "kill $$PF" EXIT; sleep 3; \
	uv run python -m mockfactory om-import --target local --om-url http://localhost:$(DEV_OM_PORT) $(1)
endef
dev-metadata:
	$(call dev_metadata,)

dev-metadata-remove:
	$(call dev_metadata,--remove)

# 模拟工厂数据（003）：按需部署模拟 MES、QMS（make up 不部署它们；可重复执行），再生成并写入三套模拟系统，最后核对 3 个案例
MONTHS ?= 12
SEED ?= 20261001
mock-data:
	KUBE_CONTEXT=kind-contexture testdata/deploy/secrets.sh
	helmfile --kube-context kind-contexture -f deploy/helmfile.yaml.gotmpl -e $(ENV) -l group=mock-sources sync --skip-deps
	for t in testdata/deploy/*/tests/smoke.sh; do $$t || exit 1; done
	uv run python -m mockfactory load --target local --months $(MONTHS) --seed $(SEED)
	uv run python -m mockfactory verify-cases --target local
	uv run python -m mockfactory provision-005

# 端到端（需 make up、make seed）：集群测试（Toolbox、AI 网关、追踪与审计）+ 浏览器演示
KUBE_CONTEXT ?= kind-contexture
e2e:
	@set -eu; ctx_e2e_tmp=$$(mktemp -d); trap 'rm -rf "$$ctx_e2e_tmp"' EXIT; \
	  kubectl --context "$(KUBE_CONTEXT)" config view --minify --flatten --raw > "$$ctx_e2e_tmp/config"; \
	  chmod 600 "$$ctx_e2e_tmp/config"; export KUBECONFIG="$$ctx_e2e_tmp/config"; \
	  uv run pytest -m cluster -o addopts="--import-mode=importlib" deploy/components tests/e2e; \
	  ctx_wrong_audience=$$(PYTHONPATH=tests uv run python tests/e2e/wrong_audience_token.py); \
	  CTX_WRONG_AUDIENCE_TOKEN="$$ctx_wrong_audience" pnpm e2e:browser; \
	  pnpm e2e:ui

# 003 专项回归会重建 MES / QMS / mock_dw，须明确选择；普通 e2e 不运行。
e2e-mock-data:
	uv run pytest -m cluster -o addopts="--import-mode=importlib" testdata/tests/cluster

# 把各组件界面转发到本机（手动验收用）
ports:
	tools/ports.sh

components-check:
	uv run python -m tools.components_check
	uv run python -m tools.keycloak_theme --check

patches-check:
	uv run python -m tools.patches_check

offline-package:
	uv run python -m tools.offline_package

# ---------- 云端（DOKS，030）：命令统一以 cloud- 开头，只作用于 .env.cloud 指定的集群，与本地 kind 命令互不越界 ----------
# 云端脚本单元测试（纯 bash）；CTX_KCOV=1 时在 kcov 下统计覆盖率（工具箱 / CI）
cloud-unit:
	tools/cloud/tests/run.sh

# 开发机工具：按 tools/cloud/tools.lock 安装到 ~/.local/bin（持久卷）
cloud-tools:
	tools/cloud/install-tools.sh

# 部署或更新整套云端环境；首次须指定 VERSION=git-<提交前 12 位>（cloud-images 流水线产出），之后省略即沿用稳定版本
cloud-deploy:
	tools/cloud/deploy.sh $(VERSION)

# 各组件云端地址、登录方式与凭证位置（不输出凭证值）
cloud-info:
	tools/cloud/info.sh

# 卸载云端环境（删除织境的 namespace、持久卷与 CRD；须输入 yes 确认）
cloud-uninstall:
	tools/cloud/uninstall.sh

# 触发 cloud-images 流水线：为当前提交推送专用标签 cloud-images/<提交前 12 位>（工作区须已提交；须确认）
cloud-images:
	tools/cloud/images.sh

# 集群内构建：TARGET=bff|web|all（默认 all，构建后部署并成为稳定版本）；TARGET=--dev / --toolbox 只构建开发 / 工具箱镜像
TARGET ?= all
cloud-build:
	tools/cloud/build.sh $(TARGET)

# 集群内工具箱：对开发机当前工作区（含未提交改动）运行，输出实时显示、退出码透传；cloud-mock-data 会清空重建模拟库，须确认
cloud-lint:
	tools/cloud/toolbox.sh lint
# DIFF_BASE=main：变更行覆盖率比较整个特性分支（默认 HEAD，只看未提交改动）
cloud-test:
	tools/cloud/toolbox.sh test
cloud-e2e:
	tools/cloud/toolbox.sh e2e
# 006 开发态元数据（对应本地 make dev-metadata / dev-metadata-remove；cloud-e2e 的资产搜索场景以此为前提）
cloud-dev-metadata:
	tools/cloud/toolbox.sh dev-metadata
cloud-dev-metadata-remove:
	tools/cloud/toolbox.sh dev-metadata-remove
cloud-seed:
	tools/cloud/toolbox.sh seed
cloud-mock-data:
	MONTHS=$(MONTHS) SEED=$(SEED) tools/cloud/toolbox.sh mock-data

# OM 升级与回滚（031，步骤见 specs/031-om-upgrade-2-1-1/quickstart.md 与 docs/operations/OM升级说明.md）
# 备份 OM 与 Airflow 元数据库到开发机 ~/.cache/contexture/om-backups/<时间戳>/（CTX_OM_BACKUP_DIR 可改）
cloud-om-backup:
	tools/cloud/om_backup.sh backup
# 用备份覆盖两库（须输入 yes）：DIR=<备份目录>；只停服务并恢复数据，之后按 quickstart 第 5 步切回旧版本并重建
cloud-om-restore:
	@[ -n "$(DIR)" ] || { echo "用法：make cloud-om-restore DIR=<备份目录>"; exit 2; }
	tools/cloud/om_backup.sh restore $(DIR)
# 元数据清单快照：ACTION=export OUT=<文件>（在集群内导出）；ACTION=compare BEFORE=<文件> AFTER=<文件>（在本机比对）
cloud-om-inventory:
ifeq ($(ACTION),compare)
	@[ -n "$(BEFORE)" ] && [ -n "$(AFTER)" ] || { echo "用法：make cloud-om-inventory ACTION=compare BEFORE=<文件> AFTER=<文件>"; exit 2; }
	uv run python -m tools.om_inventory compare $(BEFORE) $(AFTER)
else
	@[ "$(ACTION)" = export ] && [ -n "$(OUT)" ] || { echo "用法：make cloud-om-inventory ACTION=export OUT=<文件>"; exit 2; }
	tools/cloud/toolbox.sh om-inventory > $(OUT)
endif
# 升级与回滚部署前清空 Fuseki 数据卷（两版镜像的数据布局不同；RDF 之后重建；须输入 yes）
cloud-om-fuseki-reset:
	tools/cloud/om_backup.sh fuseki-reset
# 升级（或回滚）后的重建：全量搜索索引、RDF、重新部署并触发采集任务，最后检查 OM MCP
cloud-om-post-upgrade:
	tools/cloud/toolbox.sh om-post-upgrade

# 开发模式：bff / web 换成开发机工作区的代码（保存后几秒生效），Ctrl+C 结束并恢复稳定版本；TARGET=bff|web|all
cloud-dev:
	tools/cloud/dev.sh $(if $(filter bff web,$(TARGET)),$(TARGET),all)
# 开发模式异常退出（如开发机重建）后恢复稳定版本
cloud-dev-reset:
	tools/cloud/dev.sh reset

# 启停：停止后释放弹性池节点（数据保留），启动后恢复到停止前的状态；状态查看
cloud-stop:
	tools/cloud/lifecycle.sh stop
cloud-start:
	tools/cloud/lifecycle.sh start
cloud-status:
	tools/cloud/lifecycle.sh status
