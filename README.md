# LiveArea — tema para ArcherOS (archr-launcher)

Tema inspirado na tela inicial do PS Vita (LiveArea): papel de parede azul com
ondas, bolhas de vidro com sombra para os consoles e jogos, o nome do item em
foco embaixo da grade e as dicas de botão na parte de baixo.

## O que tem

- **Sistemas (fora das abas de consoles/portas):** grade de bolhas com o ícone
  de cada console (`systems/<id>.png`, uma bola de vidro com o console dentro).
  Também têm bolha: **Favoritos** (`logos/favorites.png`), **Recentes**
  (`logos/recent.png`), **Nintendo 3DS** (`systems/3ds.png`, foto real do console
  dentro da bola), **Arquivos** (`systems/app-arquivos.png`), **Archer Player**
  (`systems/Archer Player.png`) e **Tools** (`systems/tools.png`).
- **Jogos (dentro de cada console ou de Ports):** grade de bolhas redondas com
  a capa do jogo. Jogo sem capa vira uma bolha de vidro com o nome do jogo
  dentro.
- **Demais telas:** cores, vidro, foco que levanta, movimento de mola, tela de
  detalhes em hero, Configurações em barra lateral com ícones em blocos
  coloridos, avisos e menus em vidro.

Visualização padrão: **LiveArea** (id `lista`). O tema também herda as
visualizações do tema padrão.

## Instalar

Copie a pasta para o cartão (partição STORAGE) ou por SSH:

```
/storage/.config/archr-launcher/themes/livearea/
```

Depois abra **Configurações › Aparência › Tema** e escolha **LiveArea**.

Requer `archr-launcher` 0.6.2 ou mais novo (o campo `wrap` das bolhas sem capa
é dessa versão).

## Jogos sem capa

O launcher não tem uma chave para mostrar só a primeira letra do nome do jogo;
o texto de uma bolha sem capa é sempre o nome do jogo (`${item.name}`). Por
isso a bolha sem capa mostra o nome inteiro. Se o launcher ganhar um dado como
`${game.initial}`, basta trocar `text = "${item.name}"` por ele em
`[view.lista.games.el]` (`games_grid`) no `theme.toml`.

## Arquivos

```
theme.toml            o tema (cores, estilo, telas e grade de bolhas)
images/wallpaper.jpg  papel de parede (ondas azuis)
images/focus_ring.png anel de foco 9-slice da bolha selecionada
systems/*.png         bolhas de vidro de cada console, 3ds, Arquivos e Archer Player
logos/favorites.png   bolha de Favoritos (o launcher só aceita logo para coleções)
logos/recent.png      bolha de Recentes
preview.png           capa (640x480)
screenshots/          capturas de exemplo (640x480)
tools/                scripts usados para gerar as imagens e as prévias
tools/3ds_console.png foto do Nintendo 3DS usada dentro da bola (Evan-Amos,
                      Wikimedia Commons, domínio público)
```

O arquivo do Archer Player tem esse nome porque o launcher procura
`systems/app-:archer-player.png` (o id do app é `:archer-player`), e `:` não é
permitido em nomes de arquivo no Windows nem no compartilhamento Samba. A
grade do tema aceita `systems/${system.name}.png` como última fonte de imagem,
então a bolha é encontrada pelo nome que aparece na tela ("Archer Player").

As prévias em `preview.png` e `screenshots/` foram desenhadas pelo script de
prévia (`tools/mock_render.py`), não pelo launcher real.

As bolhas de `systems/` são compostas a partir das imagens de console do tema
padrão do ArcherOS (Grafite) com a bola de vidro por cima. Para usar o tema
em jogos reais, copie a pasta e teste no aparelho. Antes de publicar na loja,
confira a licença dessas imagens de console.

## Regerar as imagens

```sh
python tools/build_assets.py --default-systems <themes/default/systems do archr-launcher>
python tools/build_assets.py --extras-only   # só Favoritos, Recentes, Arquivos, Archer Player e 3DS
python tools/mock_render.py
```
