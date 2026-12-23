# Design

## Context

O `contas.Perfil` do guia já passa por aprovação. O catálogo já confere, regrava e entrega imagens (`catalogo/imagens.py`, `config.comum.entregar`).

## Decisions

### Dados

- **`contas.Perfil.foto`**: o `id` (texto) da `FotoDePerfil` aprovada, ou vazio. Nome para leitura: "foto". Entra em `CAMPOS_ENVIO`. Só no perfil de guia: no de artesão o campo não aparece, e um envio com foto é recusado.
- **`contas.FotoDePerfil`** (`id` UUID, `perfil` com `related_name="fotos"`, `arquivo`, `criado_em`): um JPEG de até 640 px no lado maior, em `media/guias/`, com nome sorteado. Some do banco e do disco com o perfil.
- O envio do guia traz `foto`: a nova, a atual ou, para remover, vazio. A atual é a do envio pendente ou, sem ele, a aprovada. Se não há foto aprovada nem nova, o campo não vai no envio, e a fila não o mostra. Um id malformado, de outro perfil ou que não existe é recusado.
- Foto que não está no perfil aprovado nem no envio pendente é apagada, do banco e do disco, ao enviar, aprovar ou recusar. Se o envio falhar, o arquivo gravado também sai.
- `apagar_arquivos_sobrando` cuida também de `media/guias/`.

### Formulário

- `/painel/perfil/<id do vínculo>/`, só para o guia: `foto` (arquivo, opcional) e, se já houver uma, `remover_foto`. Com os dois, vale o arquivo novo. Sem nenhum, a foto continua.
- Aceita o mesmo que as outras imagens: JPEG, PNG ou WebP, até 10 MB, regravada e sem metadados. A imagem só é aberta se o resto do formulário estiver certo. Recusada, o formulário volta com o motivo no campo e nada é gravado.
- A ajuda diz que a foto é pública, e que só vale enviar foto do próprio guia.
- A tela mostra a foto aprovada e a que espera aprovação, cada uma no seu cartão.

### Endereços

| Endereço | Uso | Quem |
| --- | --- | --- |
| `/painel/perfil/fotos/<uuid>.jpg` | a foto, aprovada ou pendente, só GET | dono do perfil e quem administra a seção dele |
| `/turismo/guias/fotos/<uuid>.jpg` | a foto aprovada de um guia que está no site; as outras respondem 404 | todos |

- A pública só aceita GET e HEAD e sai com `Cache-Control: no-cache`, por `config.comum.entregar`.
- **Nginx:** `/_enviados/guias/`, interno, com `nosniff`. `/painel/perfil/` aceita corpo de até 11 MB, com os mesmos limites de pedidos do portfólio. As fotos vistas no painel não contam nesses limites.

### Telas

- **Lista de guias e página do roteiro:** a foto quadrada, cortada pelo alto, em cima do nome no cartão, com o texto alternativo "Foto de <nome público>". Sem foto, o cartão fica como antes.
- **Fila de aprovação:** a foto de agora e a proposta, lado a lado.

### Log

Nada novo: `enviou` e `aprovou` citam "foto" entre os campos que mudam.

### Dados fictícios

Os dois guias de exemplo têm a foto desenhada como a dos artesãos (cabeça e ombros, sem rosto, com a palavra "EXEMPLO"), pelo mesmo caminho das enviadas. Guia de exemplo que já existe fica como está.

## Risks / Trade-offs

- Tirar a foto do site passa pela aprovação, como o telefone.
- O portal não confere se a pessoa da foto é o guia. Quem aprova confere.
