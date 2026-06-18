.libPaths("~/Rlibs")

library(ggplot2)

rag4c    <- read.csv("rag4c_syn.csv",    stringsAsFactors = FALSE)
chatgpt  <- read.csv("chatgpt_syn.csv",  stringsAsFactors = FALSE)
gemini   <- read.csv("gemini_syn.csv",   stringsAsFactors = FALSE)
spacy    <- read.csv("spacy_syn.csv",    stringsAsFactors = FALSE)
graphrag <- read.csv("graphrag_syn.csv", stringsAsFactors = FALSE)

rag4c$Method    <- "RAG4C"
chatgpt$Method  <- "ChatGPT"
gemini$Method   <- "Gemini"
spacy$Method    <- "SpaCy"
graphrag$Method <- "GraphRAG"

all_data <- rbind(rag4c, chatgpt, gemini, spacy, graphrag)

# Remove Macro-Avg
all_data <- all_data[all_data$Dataset != "Macro-Avg", ]

# ds1 -> 1, ...
all_data$DatasetNum <- as.numeric(sub("ds", "", all_data$Dataset))


# ---------- helper: line-labeled plot ----------
plot_metric <- function(metric_col, y_label, file_base) {

  Score <- all_data[[metric_col]]

  plot_df <- data.frame(
    DatasetNum = all_data$DatasetNum,
    Score      = Score,
    Method     = all_data$Method
  )

  # Endpoints for each line (last dataset)
  end_df <- do.call(
    rbind,
    lapply(split(plot_df, plot_df$Method), function(df) {
      df[which.max(df$DatasetNum), ]
    })
  )

  p <- ggplot(plot_df,
              aes(x = DatasetNum, y = Score, color = Method)) +
    geom_line() +
    geom_point(size = 2) +

    # text labels near the end of lines
    geom_text(
      data = end_df,
      aes(label = Method),
      hjust = -0.1,
      vjust = 0,
      size = 3.2,
      show.legend = FALSE
    ) +

    scale_x_continuous(breaks = 1:7,
                       expand = expansion(mult = c(0, 0.12))) +
    scale_y_continuous(limits = c(0, 1),
                       breaks = seq(0, 1, 0.1)) +

    labs(
      x = "Dataset (DS index)",
      y = y_label
    ) +

    theme_minimal(base_size = 11) +
    theme(
      panel.grid.minor = element_blank(),
      legend.position = "none",
      plot.margin = margin(t = 4, r = 4, b = 4, l = 4)
    )

  print(p)

  ggsave(paste0(file_base, ".png"),
         p, width = 7.5, height = 3.5, dpi = 300)
  ggsave(paste0(file_base, ".pdf"),
         p, width = 7.5, height = 3.5)
}

# -------- generate three figures --------
plot_metric("Precision", "Precision",
            "syn_precision_line_labeled")

plot_metric("Recall", "Recall",
            "syn_recall_line_labeled")

plot_metric("F1.score", "F1-score",
            "syn_f1_line_labeled")
