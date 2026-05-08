# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\gui\dialogs\SocialNetworksOptionsMenu.pyo
# Compiled at: 2009-12-01 03:22:27
import logging
from proto.framework.TextCatalog import TextCatalog
from client.libs.gui.dialogs.OptionsMenu import OptionsMenu
from client.libs.gui.dialogs.SupportedLanguagesMixin import SupportedLanguagesMixin
from client.libs.gui.dialogs.TwitterPinCodeDialog import TwitterPinCodeDialog
from client.libs.gui.MsgBoxMixin import MsgBoxMixin
from client.libs.TutorialManager import TutorialManager
from client.libs.network.Message import MessageOut
from client.libs.network.ProtocolDatatypes import Boolean
from client.libs.network.Protocol import tellIfClientAutoTracksQuestsMsg
from client.libs.PlayerCharacterRegistry import getOwnPlayer
from client.libs.socialnetworks.TwitterAnnouncer import TwitterAnnouncer
from client.libs.socialnetworks.SocialNetworkAccount import SocialNetworkAccount
from client.libs.socialnetworks.TwitterAPI import makeTwitterAPI

def handlesFacebookExceptions(f):

    def new_f(self, buttonID):
        self.closeMsgBox(0)
        try:
            f(self, buttonID)
        except Exception as e:
            logging.warning('A facebook exception occured: %s', e)
            self.__messageBox('facebookLoginFailed')

        return

    return new_f


class SocialNetworksOptionsMenu(OptionsMenu, SupportedLanguagesMixin, MsgBoxMixin):

    def __init__(self, gameOptions, closeCallback):
        self.ownPlayer = getOwnPlayer()
        SupportedLanguagesMixin.__init__(self)
        OptionsMenu.__init__(self, gameOptions, closeCallback)
        MsgBoxMixin.__init__(self)
        inputFieldValues = [
         ('usernameInputTwitter', 'userNameTwitter'),
         ('passwordInputTwitter', 'passwordTwitter')]
        if self.ownPlayer is not None:
            for (elementName, key) in inputFieldValues:
                elem = self.getElementByName(elementName)
                if elem:
                    value = str(self.gameOptions.localSettings.getValueInChildDict(self.ownPlayer.getName(), key, ''))
                    value = self.decrypt(value, '%s%s' % (self.ownPlayer.getName(), key))
                    elem.set(value)

        self.__oldChildDict = self.gameOptions.localSettings.getChildDictsCopy()
        self.facebookAccount = SocialNetworkAccount.makeForFacebook(gameOptions)
        self.twitterAccount = SocialNetworkAccount.makeForTwitter(gameOptions)
        self.__setupTwitterGUI()
        self.__setupFacebookGUI()
        self.fb_session = None
        return

    def __setupTwitterGUI(self):
        self.__setupSocialNetworkGUI(self.__hasValidTwitterAccount, 'Twitter')
        return

    def __setupFacebookGUI(self):
        self.__setupSocialNetworkGUI(self.__hasValidFacebookAccount, 'Facebook')
        return

    def __setupSocialNetworkGUI(self, accountFunc, network):
        button = self.getElementByName('activate' + network)
        description = self.getElementByName('description' + network)
        if accountFunc():
            textButton = TextCatalog.getClienttext('socialNetWorkDlgDeactivate' + network)
            textDescription = TextCatalog.getClienttext('socialNetWorkDlgDeactivateDescription' + network, decodeStringEscape=True)
        else:
            textButton = TextCatalog.getClienttext('socialNetWorkDlgActivate' + network)
            textDescription = TextCatalog.getClienttext('socialNetWorkDlgActivateDescription' + network, decodeStringEscape=True)
        button['text'] = textButton
        description['text'] = textDescription
        return

    def getLayoutFileName(self):
        return 'data/config/dialogs/socialNetworksOptionsMenu_Layout.ini'

    def getOptionValues(self):
        return []

    def getDefaultConstants(self):
        ret = SupportedLanguagesMixin.getDefaultConstants(self)
        ali = self.getActiveLanguageIndex()
        ret['$twitterLanguageIndex'] = self.getLanguageIndex(self.gameOptions.localSettings.getValueInChildDict(self.ownPlayer.getName(), 'languageTwitter', self.gameOptions.localSettings['activeLanguage']))
        ret['$facebookLanguageIndex'] = self.getLanguageIndex(self.gameOptions.localSettings.getValueInChildDict(self.ownPlayer.getName(), 'languageFacebook', self.gameOptions.localSettings['activeLanguage']))
        for key in [6, 7, 8, 9, 10, 11, 
         12, 13, 14, 15, 16, 17]:
            ret['$' + key] = self.gameOptions.localSettings.getValueInChildDict(self.ownPlayer.getName(), key, self.__defaultValue(key))

        return ret

    def __defaultValue(self, key):
        for start in ('levelUp', 'achievement'):
            if key.startswith(start):
                return True

        return False

    def destroy(self):
        if self.gameOptions:
            self.writeLocalSettings()
            MsgBoxMixin.destroy(self)
            OptionsMenu.destroy(self)
        return

    def closeMsgBox(self, buttonId):
        MsgBoxMixin.closeMsgBox(self, buttonId)
        return

    def encrypt(self, _string, _key):
        if type(_string) == unicode:
            _string = _string.encode('utf8')
        encString = _string.encode('hex')
        return encString

    def decrypt(self, _string, _key):
        string = _string.decode('hex')
        return string

    def msgBox(self, text):
        self.msgBoxEx(text, ['buttonOk'], [self.closeMsgBox], shadeScreen=True)
        return

    def activateTwitterClickHandler(self):
        if self.__hasValidTwitterAccount():
            self.__deactivateTwitter()
        else:
            self.__activateTwitter()
        return

    def __deactivateTwitter(self):
        self.__storeTwitterOptions('', '')
        messenger.send('setTwitterApi', [None])
        self.__messageBox('twitterAccountDeactivated')
        return

    def __activateTwitter(self):
        self.closeMsgBox(0)
        self.__messageBoxEx('twitterWebPassword', ['buttonOpenBrowser'], [self.__queryTwitterPassword])
        return

    def __queryTwitterPassword(self, buttonID):
        self.closeMsgBox(0)
        api = makeTwitterAPI()
        if api.openAuthorizationUrl():
            TwitterPinCodeDialog((lambda pin: self.__tryLoginTwitter(api, pin)), self.__abortLoginTwitter)
        else:
            self.__messageBox('failedOpenBrowser')
        return

    def __abortLoginTwitter(self):
        return

    def __tryLoginTwitter(self, api, pin):
        if api.verifyPin(pin):
            (key, secret) = api.getAccessToken()
            self.__storeTwitterOptions(key, secret)
            messenger.send('setTwitterApi', [api])
            self.__messageBox('twitterAccountActivated')
        else:
            self.__messageBoxEx('twitterAccountFailed', ['buttonCancel', 'buttonRetry'], [self.closeMsgBox, self.__queryTwitterPassword])
        return

    def __storeTwitterOptions(self, username, password):
        self.__setOwnPlayerValue('userNameTwitter', (lambda : self.encrypt(username, '%suserNameTwitter' % self.ownPlayer.getName())))
        self.__setOwnPlayerValue('passwordTwitter', (lambda : self.encrypt(password, '%spasswordTwitter' % self.ownPlayer.getName())))
        self.__setupTwitterGUI()
        return

    def achievementsCheckButtonTwitterChangedHandler(self, value):
        self.__setOwnPlayerValue('achievementTwitter', value == 1)
        return

    def questsCheckButtonTwitterChangedHandler(self, value):
        self.__setOwnPlayerValue('questTwitter', value == 1)
        return

    def loginCheckButtonTwitterChangedHandler(self, value):
        self.__setOwnPlayerValue('loginTwitter', value == 1)
        return

    def logoutCheckButtonTwitterChangedHandler(self, value):
        self.__setOwnPlayerValue('logoutTwitter', value == 1)
        return

    def locationCheckButtonTwitterChangedHandler(self, value):
        self.__setOwnPlayerValue('locationTwitter', value == 1)
        return

    def levelUpCheckButtonTwitterChangedHandler(self, value):
        self.__setOwnPlayerValue('levelUpTwitter', value == 1)
        return

    def __hasValidTwitterAccount(self):
        self.twitterAccount.hasAccountChanged()
        return self.twitterAccount.isValidAccount()

    def twitterLanguageOptionSelectHandler(self, option, element):
        self.__setOwnPlayerValue('languageTwitter', self.getLanguageFromIndex(option))
        return

    def activateFacebookClickHandler(self):
        if self.__hasValidFacebookAccount():
            self.__deactivateFacebookDlg()
            self.fb_session = None
        else:
            self.__activateFacebookDlg()
        return

    def __deactivateFacebookDlg(self):
        self.__setFacebookValues((lambda : ''), (lambda : ''), (lambda : ''))
        messenger.send('setFacebookApi', [None])
        self.__messageBox('facebookAccountDeactivated')
        return

    def __activateFacebookDlg(self, *args):
        self.closeMsgBox(0)
        self.__messageBoxEx('facebookWebPassword', ['buttonOpenBrowser'], [self.__queryFacebookPassword])
        return

    @handlesFacebookExceptions
    def __queryFacebookPassword(self, buttonID):
        import facebook
        self.fb_session = None
        self.fb = facebook.Facebook('d8a559f16b32633129f03cc982d6875a', '9825d35695a6b96dc7c3ba797c927a13')
        self.fb.auth.createToken()
        self.fb.login()
        self.__messageBoxEx('facebookPasswordEntered', ['buttonContinueActivation'], [self.__validateFacebookPassword])
        return

    def __checkPermissions(self):
        publish_stream = self.fb.users.hasAppPermission('publish_stream')
        offline_access = self.fb.users.hasAppPermission('offline_access')
        return (publish_stream, offline_access)

    @handlesFacebookExceptions
    def __validateFacebookPassword(self, buttonID):
        if self.fb_session is None:
            try:
                self.fb_session = self.fb.auth.getSession()
            except Exception as e:
                self.__messageBoxEx('facebookLoginFailed', ['buttonCancel', 'buttonRetry'], [self.closeMsgBox, self.__activateFacebookDlg])
                return

        (publish_stream, offline_access) = self.__checkPermissions()
        if not publish_stream and not offline_access:
            self.__messageBoxEx('facebookWebPermissionsAll', ['buttonOpenBrowser'], [self.__queryFacebookPermissions])
        elif not publish_stream and offline_access:
            self.__messageBoxEx('facebookWebPermissionsPostToWall', ['buttonOpenBrowser'], [self.__queryFacebookPermissions])
        elif publish_stream and not offline_access:
            self.__messageBoxEx('facebookWebPermissionsStayLoggedIn', ['buttonOpenBrowser'], [self.__queryFacebookPermissions])
        else:
            self.__facebookConfiguredSuccessMessage()
        return

    @handlesFacebookExceptions
    def __queryFacebookPermissions(self, buttonID):
        self.fb.request_permissions()
        self.__messageBoxEx('facebookPermissionsGranted', ['buttonContinueActivation'], [self.__validateFacebookPermissions])
        return

    @handlesFacebookExceptions
    def __validateFacebookPermissions(self, buttonID):
        (publish_stream, offline_access) = self.__checkPermissions()
        if not publish_stream or not offline_access:
            self.__messageBoxEx('facebookPermissionsFailed', ['buttonCancel', 'buttonRetry'], [self.closeMsgBox, self.__validateFacebookPassword])
        else:
            self.__facebookConfiguredSuccessMessage()
        return

    def __facebookConfiguredSuccessMessage(self):
        self.closeMsgBox(0)
        self.__messageBoxEx('facebookConfiguredSuccessfully', ['buttonOk'], [self.__activateFacebook])
        return

    def __activateFacebook(self, buttonID):
        self.closeMsgBox(0)
        self.__setFacebookValues((lambda : self.encrypt(self.fb_session['secret'], '%sfacebookSecret' % self.ownPlayer.getName())), (lambda : self.encrypt(str(self.fb_session['uid']), '%sfacebookUid' % self.ownPlayer.getName())), (lambda : self.encrypt(self.fb_session['session_key'], '%sfacebookSessionKey' % self.ownPlayer.getName())))
        messenger.send('setFacebookApi', [self.fb])
        return

    def __setFacebookValues(self, fun_secret, fun_uid, fun_session):
        self.__setOwnPlayerValue('passwordFacebook', fun_secret)
        self.__setOwnPlayerValue('userNameFacebook', fun_uid)
        self.__setOwnPlayerValue('sessionKeyFacebook', fun_session)
        self.__setupFacebookGUI()
        return

    def levelUpCheckButtonFacebookChangedHandler(self, value):
        self.__setOwnPlayerValue('levelUpFacebook', value == 1)
        return

    def achievementsCheckButtonFacebookChangedHandler(self, value):
        self.__setOwnPlayerValue('achievementFacebook', value == 1)
        return

    def questsCheckButtonFacebookChangedHandler(self, value):
        self.__setOwnPlayerValue('questFacebook', value == 1)
        return

    def loginCheckButtonFacebookChangedHandler(self, value):
        self.__setOwnPlayerValue('loginFacebook', value == 1)
        return

    def logoutCheckButtonFacebookChangedHandler(self, value):
        self.__setOwnPlayerValue('logoutFacebook', value == 1)
        return

    def locationCheckButtonFacebookChangedHandler(self, value):
        self.__setOwnPlayerValue('locationFacebook', value == 1)
        return

    def facebookLanguageOptionSelectHandler(self, option, element):
        self.__setOwnPlayerValue('languageFacebook', self.getLanguageFromIndex(option))
        return

    def __hasValidFacebookAccount(self):
        self.facebookAccount.hasAccountChanged()
        return self.facebookAccount.isValidAccount() and self.facebookAccount.sessionKey()

    def __messageBox(self, clientText):
        self.msgBox(TextCatalog.getClienttext(clientText, decodeStringEscape=True))
        return

    def __messageBoxEx(self, clientText, buttonNames, callbacks):
        self.msgBoxEx(TextCatalog.getClienttext(clientText, decodeStringEscape=True), buttonNames, callbacks, shadeScreen=True)
        return

    def __setOwnPlayerValue(self, setting, value):
        if self.ownPlayer is not None:
            if callable(value):
                value = value()
            self.gameOptions.localSettings.setValueInChildDict(self.ownPlayer.getName(), setting, value)
        return

    def wasValueChanged(self):
        oldChildDict = self.__oldChildDict
        dictCopy = self.gameOptions.localSettings.getChildDictsCopy()
        return oldChildDict != dictCopy

    def writeLocalSettings(self):
        if self.wasValueChanged():
            self.gameOptions.localSettings.write()
        return

    def closeButtonClickHandler(self):
        self.doClose()
        return


# return  # was bare module-level return
