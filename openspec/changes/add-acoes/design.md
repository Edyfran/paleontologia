# Design

> Falta uma resposta antes do código: se a foto com rosto achado pode ir ao ar sem borrão (ver "Pendente" no `proposal.md`). O resto não depende dela.

## Context

Login, papéis, log, envio de imagens (`catalogo.imagens.processar`) e entrega de arquivos pelo Nginx já existem. `contas.permissoes.pode_publicar(usuario, slug)` diz quem publica em cada seção, e `pode_editar_infografico(usuario)` diz quem altera os números. As seções `reflorestamento` e `educacao` já existem.

## Goals / Non-Goals

**Goals:** ações por área, fotos com borrão de rostos e infográfico do reflorestamento.

**Non-Goals:** página que misture áreas, borrão em fotos de artesãos e guias, vídeo e comentários. Reconhecer quem é a pessoa: o portal só procura onde há um rosto.

## Decisions

### Dados (app `acoes`)

- **`Acao`**: `secao`, `titulo` (até 150), `slug` (único, gerado na criação, não muda), `relato` (até 10.000), `local` (texto, até 200), `data` (do que foi feito), `publicada` (falso até publicar), `criado_em`.
- **`Foto`** (`id` UUID): `acao`, `arquivo`, `descricao` (texto alternativo, até 300, obrigatória), `ordem`, `pronta` (falso até passar pela tela de borrar), `rostos` (JSON com as regiões achadas; esvaziado quando a foto fica pronta), `criado_em`. Até 20 por ação.
- **`Numero`** do infográfico: `valor` (texto, até 20, como "12 mil"), `rotulo` (até 80), `ordem`. Até 8.
- **Áreas com ações:** uma lista só no código, com `reflorestamento` e `educacao`. Outra área entra acrescentando a seção e um item na lista.

### Da foto enviada à foto publicada

1. A imagem passa por `catalogo.imagens.processar`: conferida, reduzida para até 2000 px e sem metadados. O arquivo que veio do aparelho nunca é gravado.
2. No mesmo tipo de processo separado, com limite de tempo e de memória e sem as variáveis de ambiente do portal, a detecção procura rostos.
3. A versão sem borrão fica em `media/acoes-rascunho/`, que o Nginx não alcança. Só quem administra a seção a vê, pelo Django, sem cache.
4. **Se achou rosto, a tela de borrar abre.** Se não achou, a foto espera na lista com o botão "Conferir e borrar", porque a detecção pode falhar.
5. Ao confirmar, o servidor grava a foto final em `media/acoes/` com nome novo e apaga a versão sem borrão quando a transação termina.
6. **Foto não confirmada nunca aparece no site.** A versão sem borrão que ficar parada é apagada, com a linha, depois de 24 horas, pelo comando `apagar_arquivos_sobrando`.

Depois de confirmada, a foto pode ser borrada de novo em outro lugar, mas nenhum borrão pode ser desfeito. Para isso, a pessoa envia a foto outra vez.

### Detecção

- **YuNet** pelo OpenCV (`opencv-python-headless`, versão fixa). O modelo tem 230 KB e licença MIT, e fica no repositório com a licença. Nada é enviado a outro serviço.
- Medido em 2026-12-23 com o OpenCV 5.1.0: cerca de 0,1 s por foto de 2000 px e 325 MB de memória. Achou rostos a partir de 10 px de largura e com a cabeça inclinada até 180 graus. Foi uma foto só, de um adulto de frente: **perfil, rosto coberto e grupo de crianças ainda não foram medidos**.
- Limiar baixo (0,3): é melhor marcar um rosto que não existe do que deixar passar um.
- Se a detecção falhar, a foto não é aceita, e o aviso pede para tentar de novo. Nunca segue como se não houvesse rosto.

### Borrão

- Feito no servidor: a região é reduzida a poucos blocos, ampliada e suavizada. Um borrão leve poderia ser revertido por programa. A região do rosto achado cresce 30% para cobrir cabelo e queixo.
- O formulário manda só regiões, em frações da largura e da altura: os rostos escolhidos e os traços do pincel (`{"pontos": [[x, y], ...], "raio": r}`). O servidor confere os limites e aplica. A imagem nunca volta do navegador.
- **Todos os rostos achados começam marcados para borrar.** Quem confere desmarca os que não quer.
- Sem JavaScript, os rostos achados aparecem numerados na foto, com uma caixa para cada um. O pincel precisa de JavaScript e funciona com mouse e dedo. Pelo teclado, dá para mover e aumentar um círculo e aplicá-lo.

### Telas

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/acoes/` | só as áreas, sem nenhuma ação | todos |
| `/acoes/<seção>/` | as ações da área, da mais nova para a mais antiga, 12 por página; no reflorestamento, o infográfico em cima | todos |
| `/acoes/<seção>/<slug>/` | a ação, com fotos, relato, local e data | todos |
| `/acoes/fotos/<uuid>.jpg` | foto pronta de ação publicada | todos |
| `/painel/acoes/` | ações das seções que a pessoa administra | `pode_publicar` em alguma área |
| `/painel/acoes/nova/`, `/painel/acoes/<id>/` | texto e fotos | `pode_publicar` na seção |
| `/painel/acoes/<id>/publicar/`, `.../retirar/`, `.../excluir/` | só por POST | `pode_publicar` na seção |
| `/painel/acoes/fotos/<uuid>/` | tela de borrar | `pode_publicar` na seção |
| `/painel/infografico/` | os números | `pode_editar_infografico` |

- Publicar é direto, sem fila. Retirar tira do ar sem apagar. Excluir apaga a ação e as fotos.
- Tudo entra no log, na seção da ação: criar, alterar, publicar, retirar, excluir e confirmar foto, com o número de regiões borradas. Os números do infográfico entram na seção `reflorestamento`.

## Risks / Trade-offs

- A detecção erra. O que protege a criança é a pessoa que confere cada foto antes de publicar.
- O OpenCV aumenta a imagem do Docker em cerca de 170 MB.
- Quem administra a seção vê a foto sem borrão até confirmar. Uma cópia de segurança feita nesse intervalo pode guardá-la: `media/acoes-rascunho/` precisa ficar fora das cópias.
