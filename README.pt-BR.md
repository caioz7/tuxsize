# TuxSize

**Português** · [English](README.md) · [Español](README.es.md)

Analisador de espaço em disco para Linux, inspirado no TreeSize. Escrito em Python 3 com tkinter, usando só a biblioteca padrão.

![TuxSize — árvore de pastas com gráfico dos maiores itens](assets/screenshots/tema-escuro.png)

## Capturas de tela

### Maiores arquivos e tipos de arquivo

Encontre o que está ocupando espaço: os maiores arquivos (com filtro por nome) e o consumo por extensão.

| Maiores arquivos | Tipos de arquivo |
|---|---|
| ![Aba Maiores arquivos](assets/screenshots/maiores-arquivos.png) | ![Aba Tipos de arquivo](assets/screenshots/tipos-de-arquivo.png) |

### Temas

Cinco temas, com prévia ao passar o mouse sobre o nome (Ctrl+T alterna entre eles).

| Claro | Cyber |
|---|---|
| ![Tema Claro](assets/screenshots/tema-claro.png) | ![Tema Cyber](assets/screenshots/tema-cyber.png) |
| **Midnight** | **Garden** |
| ![Tema Midnight](assets/screenshots/tema-midnight.png) | ![Tema Garden](assets/screenshots/tema-garden.png) |

> Os exemplos acima foram gerados escaneando uma pasta de demonstração (interface em português).

## Requisitos

- Python 3.8+
- tkinter: `sudo apt install python3-tk` (Debian/Ubuntu) · `sudo dnf install python3-tkinter` (Fedora) · `sudo pacman -S tk` (Arch)
- Opcional: `gio` (já vem no GNOME/glib2) ou `trash-cli`, para mandar para a Lixeira itens que estão em outra partição

## Uso

```bash
python3 tuxsize.py                # abre com a última pasta usada
python3 tuxsize.py /var/log       # já escaneia a pasta indicada
./install.sh                      # instala em ~/.local (menu de apps + comando `tuxsize`)
./install.sh --uninstall
```

## Recursos

- Árvore de pastas ordenada por tamanho, com barra de %, nº de arquivos/pastas e data da última modificação (clique nos cabeçalhos para ordenar)
- Painel lateral com gráfico dos maiores itens da pasta selecionada (clique localiza o item, duplo clique entra na pasta)
- Abas **Maiores arquivos** (com filtro por nome) e **Tipos de arquivo** (por extensão)
- **5 temas**, escolhidos num seletor na barra (ou em Exibir → Tema). Passar o mouse (ou as setas) sobre o nome de um tema mostra uma prévia; clicar confirma e fechar o seletor sem clicar volta ao tema anterior. Ctrl+T também alterna entre eles:
  - **Escuro** e **Claro**
  - **Cyber**: cyberpunk, neon ciano/magenta/amarelo, fonte monoespaçada, grade synthwave, brilho, scanline animada e título que tremula como letreiro
  - **Midnight**: escuro com vermelho sangue, brilho pulsando no ritmo de um coração e gotas escorrendo pelo painel
  - **Garden**: floresta, com fundo verde-escuro, folhagem em verdes vivos e toques de madeira
  - As animações podem ser desligadas em Ferramentas → Opções
- **Idiomas**: português, inglês e espanhol (Ferramentas → Idioma). Na primeira execução, o idioma segue o do sistema
- **Barra de disco no rodapé** com usado, livre e total do disco onde está a pasta exibida, nas cores do tema (fica vermelha/alerta acima de 90%)
- Unidades Auto/B/KB/MB/GB/TB
- Modo **tamanho dos arquivos** (como `du --apparent-size`) ou **espaço ocupado em disco** (como `du`)
- Navegação: entrar na pasta (Enter), subir (Backspace), reescanear só a seleção (F5)
- Menu de contexto (botão direito): abrir, mostrar no gerenciador de arquivos, abrir terminal, **renomear** (F2), **copiar nome**, **copiar caminho**, **copiar diretório pai** e propriedades
- Renomear confere se o nome é válido e se já existe outro item igual, e respeita as mesmas proteções da exclusão (caminhos do sistema, pastas pessoais, pontos de montagem)
- Ícone próprio na janela, no menu de aplicativos e no "Sobre" (arquivos em `assets/`)
- **Excluir**: mover para a Lixeira (Del) ou excluir permanentemente (Shift+Del), sempre com confirmação. Os totais são atualizados sem precisar escanear de novo
- Exporta as pastas para CSV (caminho, bytes, arquivos, pastas, data de modificação)

## Segurança e precisão

- Não segue links simbólicos, e cada hardlink é contado uma vez só
- `/proc`, `/sys`, `/dev` e `/run` ficam fora da varredura (dá para mudar em Ferramentas → Opções). A opção "não atravessar partições" equivale ao `du -x`
- A exclusão é bloqueada em caminhos críticos (`/`, `/etc`, `/usr`, `/home`, `~`…), em pastas pessoais (`/home/*`), na pasta exibida no topo, em pontos de montagem e em pastas que têm outro disco montado dentro
- Rodando como root, qualquer coisa dentro de `/usr`, `/etc`, `/boot`, `/var/lib` etc. também fica bloqueada
- Antes de excluir, o app confere se o item ainda é o mesmo da varredura (não sumiu, não virou link, não mudou de tipo)
- O CSV exportado protege contra injeção de fórmulas no Excel/LibreOffice
- Pastas sem permissão de leitura aparecem em vermelho, com o motivo

## Escanear o sistema inteiro

Sem root, as pastas protegidas aparecem como "Permissão negada". Para ver tudo:

```bash
xhost +si:localuser:root      # libera só o root local para abrir janelas (Wayland/X11)
sudo python3 tuxsize.py /
xhost -si:localuser:root      # revoga depois
```

Prefira `sudo` sem `-E`: assim a configuração e a Lixeira do root ficam separadas das suas. O título da janela mostra **[ROOT]** nesse modo.

Configuração salva em `~/.config/tuxsize/config.json`.

Enquanto estiver vazia, o "Sobre" mostra "em breve".

## Limitações conhecidas

- Toda a árvore fica na memória: pastas com milhões de arquivos podem ocupar algumas centenas de MB de RAM
- As abas "Maiores arquivos" e "Tipos" são calculadas na thread da interface; com milhões de arquivos a tela pode travar por alguns segundos

## Licença e marcas

Código sob licença MIT (arquivo `LICENSE`). "TreeSize" é marca da JAM Software GmbH; este projeto não tem relação com ela.
