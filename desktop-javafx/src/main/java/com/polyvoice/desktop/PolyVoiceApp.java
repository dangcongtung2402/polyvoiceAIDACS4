package com.polyvoice.desktop;

import com.polyvoice.desktop.core.backend.BackendHealthService;
import com.polyvoice.desktop.features.dashboard.view.DashboardController;
import com.polyvoice.desktop.features.dashboard.viewmodel.DashboardViewModel;
import javafx.application.Application;
import javafx.fxml.FXMLLoader;
import javafx.scene.Scene;
import javafx.stage.Stage;

public final class PolyVoiceApp extends Application {
    @Override
    public void start(Stage stage) throws Exception {
        DashboardViewModel viewModel = new DashboardViewModel(new BackendHealthService());
        FXMLLoader loader = new FXMLLoader(PolyVoiceApp.class.getResource("features/dashboard/view/dashboard.fxml"));
        loader.setControllerFactory(type -> type.cast(new DashboardController(viewModel)));
        Scene scene = new Scene(loader.load(), 1440, 810);
        DashboardController controller = loader.getController();
        controller.attach(scene);
        viewModel.refreshHealth(BackendHealthService.defaultBaseUrl());

        stage.setTitle("PolyVoice AI Desktop");
        stage.setMinWidth(1080);
        stage.setMinHeight(650);
        stage.setScene(scene);
        stage.show();
    }

    public static void main(String[] args) {
        launch(args);
    }
}
