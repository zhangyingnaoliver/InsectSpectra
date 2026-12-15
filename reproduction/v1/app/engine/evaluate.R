# For each repeat, pool OOF predictions once per ID; keep repeats as dependent descriptions.
write_evaluation <- function(pred, out) {
  groups <- split(seq_len(nrow(pred)),list(pred$object,pred$repeat_id),drop=TRUE)
  overall <- list();daily <- list()
  for (ii in groups) {
    d <- pred[ii,,drop=FALSE]
    check(unique_ids(d$observation_id),"Duplicate assessment ID within repeat/object")
    tags <- data.frame(object=d$object[1],repeat_id=d$repeat_id[1],scheme=d$scheme[1])
    results <- lapply(split(seq_len(nrow(d)),d$observed),function(rows) {
      tt <- d[rows,,drop=FALSE]
      cbind(tags,time_value=tt$observed[1],n_groups=length(unique(tt$group_id)),
            as.data.frame(as.list(metric_vector(tt$observed,tt$predicted))))
    })
    times <- do.call(rbind,results)
    daily[[length(daily)+1L]] <- times
    overall[[length(overall)+1L]] <- cbind(tags,n_groups=length(unique(d$group_id)),
      as.data.frame(as.list(metric_vector(d$observed,d$predicted))),
      equal_time_rmse=sqrt(mean(times$rmse^2)),equal_time_mae=mean(times$mae))
  }
  m <- do.call(rbind,overall)
  write_export(m,file.path(out,"metrics.csv"))
  write_export(do.call(rbind,daily),file.path(out,"metrics_by_time.csv"))
  summary <- do.call(rbind,lapply(split(m,m$object),function(rows) {
    ok <- is.finite(rows$rmse)
    data.frame(object=rows$object[1],repeats=nrow(rows),complete_repeats=sum(ok),
      mean_rmse=if(all(ok))mean(rows$rmse) else NA_real_,
      sd_rmse_descriptive=if(all(ok) && nrow(rows)>1L)stats::sd(rows$rmse) else NA_real_)
  }))
  write_export(summary,file.path(out,"metrics_stability.csv"))
}

