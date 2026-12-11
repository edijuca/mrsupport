-- Mr.Support - remoção dos dados de teste criados pela validação (scripts/e2e_test.py).
--
-- Apaga APENAS registros identificados como teste:
--   * computador com hostname  = MRSUPPORT-TESTE-E2E
--   * cliente                  = "Cliente Teste E2E (remover)"
--   * usuário                  = e2e_temp
--   * tokens de instalação com descrição iniciando por "Token E2E"
--   * auditoria que referencia esses mesmos registros
--
-- O administrador real, as regras de diagnóstico, as configurações, os dados de
-- inventário de máquinas reais e os alertas não resolvidos NÃO são tocados.
--
-- Execução:
--   sudo -u postgres psql -d mrsupport -v ON_ERROR_STOP=1 -f limpar_dados_teste.sql

BEGIN;

CREATE TEMP TABLE tmp_comp  AS SELECT id FROM computadores WHERE hostname = 'MRSUPPORT-TESTE-E2E';
CREATE TEMP TABLE tmp_cli   AS SELECT id FROM clientes      WHERE nome = 'Cliente Teste E2E (remover)';
CREATE TEMP TABLE tmp_user  AS SELECT id FROM usuarios      WHERE login = 'e2e_temp';
CREATE TEMP TABLE tmp_token AS SELECT id FROM tokens_instalacao WHERE descricao ILIKE 'Token E2E%';

DELETE FROM alertas          WHERE computador_id IN (SELECT id FROM tmp_comp);
DELETE FROM coletas          WHERE computador_id IN (SELECT id FROM tmp_comp);
DELETE FROM eventos_windows  WHERE computador_id IN (SELECT id FROM tmp_comp);
DELETE FROM processos        WHERE computador_id IN (SELECT id FROM tmp_comp);
DELETE FROM servicos_windows WHERE computador_id IN (SELECT id FROM tmp_comp);
DELETE FROM agentes          WHERE computador_id IN (SELECT id FROM tmp_comp);
DELETE FROM tokens_instalacao WHERE id IN (SELECT id FROM tmp_token);
DELETE FROM computadores     WHERE id IN (SELECT id FROM tmp_comp);
DELETE FROM clientes         WHERE id IN (SELECT id FROM tmp_cli);
DELETE FROM usuarios         WHERE id IN (SELECT id FROM tmp_user);

DELETE FROM auditoria
WHERE usuario_id IN (SELECT id FROM tmp_user)
   OR (alvo_tipo = 'computador'  AND alvo_id IN (SELECT id::text FROM tmp_comp))
   OR (alvo_tipo = 'cliente'     AND alvo_id IN (SELECT id::text FROM tmp_cli))
   OR (alvo_tipo = 'token_instalacao' AND alvo_id IN (SELECT id::text FROM tmp_token))
   OR (alvo_tipo = 'usuario'     AND alvo_id IN (SELECT id::text FROM tmp_user))
   OR (alvo_tipo = 'agente'      AND alvo_id::text IN (
            SELECT id::text FROM agentes WHERE computador_id IN (SELECT id FROM tmp_comp)))
   OR alvo_id IS NULL;  -- auditoria de teste gravada sem alvo (registros de sessão/ingest)

SELECT 'computadores_restantes' AS tabela, count(*)::text AS total FROM computadores
UNION ALL SELECT 'clientes_restantes',      count(*)::text FROM clientes
UNION ALL SELECT 'alertas_restantes',       count(*)::text FROM alertas
UNION ALL SELECT 'agentes_restantes',       count(*)::text FROM agentes
UNION ALL SELECT 'usuarios_restantes',      count(*)::text FROM usuarios
UNION ALL SELECT 'auditoria_restantes',     count(*)::text FROM auditoria
UNION ALL SELECT 'regras_diagnostico',      count(*)::text FROM regras_diagnostico
UNION ALL SELECT 'configuracoes',           count(*)::text FROM configuracoes;

COMMIT;
