# Mídia kit vivo · Casting HAPU

Páginas públicas dos influenciadores do casting exclusivo da HAPU, em casting.hapucc.com/<influ>.
Geradas automaticamente toda semana a partir da API do Instagram. Não edite à mão: as mudanças são sobrescritas na próxima atualização.

## Como atualizar
`META_TOKEN=<chave da Meta> python3 _gerador/gerar.py --planilha "<[HAPU.CC] CASTING DASHBOARD 2027.xlsx>"`
Lê a aba DADOS INFLUS (só status ATIVO) e PROJETOS, busca o Instagram e regrava `/<influ>/index.html`.
Ajustes manuais (exclusões, destaques, cases extras, TikTok mensal) ficam em `_gerador/ajustes.json`.
A chave da Meta nunca entra neste repositório (ele é público): fica na planilha de sistema no SharePoint.
